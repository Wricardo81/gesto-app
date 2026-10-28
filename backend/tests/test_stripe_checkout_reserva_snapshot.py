from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from sqlalchemy import (
    Column, DateTime, Integer, MetaData, String, Table,
)
from sqlalchemy.sql import Select

from services.stripe_checkout_reserva_snapshot import (
    consultar_snapshot_reserva_checkout as consultar,
)


metadata = MetaData()
tabela = Table(
    "stripe_checkout_reservas_teste_snapshot",
    metadata,
    Column("barbearia_id", Integer),
    Column("tentativa_id", String),
    Column("payload_fingerprint", String),
    Column("estado", String),
    Column("stripe_checkout_session_id", String),
    Column("expira_em", DateTime),
)


class Resultado:
    def __init__(self, linha):
        self.linha = linha

    def mappings(self):
        return self

    def one_or_none(self):
        return self.linha


class Sessao:
    def __init__(
        self, linha=None, erro=False,
        erro_rollback=False, erro_close=False,
    ):
        self.linha = linha
        self.erro = erro
        self.erro_rollback = erro_rollback
        self.erro_close = erro_close
        self.consultas = []
        self.rollbacks = 0
        self.closes = 0
        self.commits = 0

    def execute(self, consulta):
        assert isinstance(consulta, Select)
        self.consultas.append(consulta)
        if self.erro:
            raise RuntimeError("Falha de leitura simulada")
        return Resultado(self.linha)

    def rollback(self):
        self.rollbacks += 1
        if self.erro_rollback:
            raise RuntimeError("Falha rollback simulada")

    def close(self):
        self.closes += 1
        if self.erro_close:
            raise RuntimeError("Falha close simulada")


def dados():
    return {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_825",
        "payload_fingerprint": "a" * 64,
        "estado": "sessao_criada",
        "stripe_checkout_session_id": "cs_test_825",
        "expira_em": datetime.now(timezone.utc),
    }


def executar(sessao, comercial=None):
    if comercial is None:
        comercial = Sessao()

    resultado = consultar(
        abrir_sessao=lambda: sessao,
        db_comercial=comercial,
        tabela=tabela,
        barbearia_id=15,
    )
    return resultado, comercial


def test_snapshot_encontrado_e_independente():
    origem = dados()
    sessao = Sessao(linha=origem)
    (estado, snapshot), comercial = executar(sessao)

    assert estado == "reserva_encontrada"
    assert snapshot == origem
    assert snapshot is not origem

    origem["estado"] = "alterado"
    assert snapshot["estado"] == "sessao_criada"

    assert sessao.rollbacks == 1
    assert sessao.closes == 1
    assert sessao.commits == 0
    assert comercial.rollbacks == 0
    assert comercial.closes == 0
    assert comercial.commits == 0


def test_reserva_ausente():
    sessao = Sessao()
    resultado, _ = executar(sessao)

    assert resultado == ("reserva_ausente", None)
    assert sessao.rollbacks == 1
    assert sessao.closes == 1


def test_empresa_divergente_bloqueada():
    sessao = Sessao(linha={**dados(), "barbearia_id": 99})
    resultado, _ = executar(sessao)

    assert resultado == ("bloquear", None)
    assert sessao.rollbacks == 1


def test_falha_de_consulta_bloqueada():
    sessao = Sessao(erro=True)
    resultado, _ = executar(sessao)

    assert resultado == ("erro_persistencia", None)
    assert sessao.rollbacks == 1
    assert sessao.closes == 1


@pytest.mark.parametrize("falha", [
    "erro_rollback",
    "erro_close",
])
def test_falha_de_finalizacao_nao_entrega_snapshot(falha):
    sessao = Sessao(linha=dados(), **{falha: True})
    resultado, _ = executar(sessao)

    assert resultado == ("erro_persistencia", None)
    assert sessao.rollbacks == 1
    assert sessao.closes == 1


def test_nao_reutiliza_sessao_comercial():
    comercial = Sessao(linha=dados())

    resultado = consultar(
        abrir_sessao=lambda: comercial,
        db_comercial=comercial,
        tabela=tabela,
        barbearia_id=15,
    )

    assert resultado == ("erro_isolamento", None)
    assert comercial.rollbacks == 0
    assert comercial.closes == 0
    assert comercial.commits == 0


@pytest.mark.parametrize("empresa", [None, 0, -1, True, "15"])
def test_empresa_invalida_nao_consulta(empresa):
    sessao = Sessao(linha=dados())

    resultado = consultar(
        abrir_sessao=lambda: sessao,
        db_comercial=Sessao(),
        tabela=tabela,
        barbearia_id=empresa,
    )

    assert resultado == ("bloquear", None)
    assert sessao.consultas == []
    assert sessao.closes == 0


def test_falha_ao_abrir_sessao():
    def falhar():
        raise RuntimeError("Falha simulada")

    resultado = consultar(
        abrir_sessao=falhar,
        db_comercial=Sessao(),
        tabela=tabela,
        barbearia_id=15,
    )

    assert resultado == ("erro_persistencia", None)


def test_nenhuma_operacao_stripe_ou_commit():
    import ast
    from pathlib import Path

    caminho = (
        Path(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_snapshot.py"
    )

    raiz = ast.parse(caminho.read_text(encoding="utf-8"))
    nomes = {
        ast.unparse(no.func)
        for no in ast.walk(raiz)
        if isinstance(no, ast.Call)
    }

    assert "stripe.checkout.Session.create" not in nomes
    assert "stripe.checkout.Session.retrieve" not in nomes
    assert "sessao.commit" not in nomes
    assert "db_comercial.commit" not in nomes
