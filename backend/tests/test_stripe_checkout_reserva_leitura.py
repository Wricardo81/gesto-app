"""
Testes da leitura transacional de reserva Stripe.

Executa SQLAlchemy com sessao simulada.
Nao conecta ao banco ou Stripe.
"""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import OperationalError


SERVICO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_leitura.py"
)

CONFERENCIA = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_conferencia.py"
)

ambiente = {}

exec(
    compile(
        ast.parse(SERVICO.read_text(encoding="utf-8-sig")),
        str(SERVICO),
        "exec",
    ),
    ambiente,
)

ambiente_conferencia = {}

exec(
    compile(
        ast.parse(CONFERENCIA.read_text(encoding="utf-8-sig")),
        str(CONFERENCIA),
        "exec",
    ),
    ambiente_conferencia,
)

consultar = ambiente["consultar_reserva_checkout_persistida"]
conferir = ambiente_conferencia[
    "conferir_reserva_checkout_existente"
]

FINGERPRINT = "a" * 64


class ColunaSimulada:
    def __eq__(self, valor):
        return ("barbearia_id", valor)


class ModeloSimulado:
    __tablename__ = "stripe_checkout_reservas"
    barbearia_id = ColunaSimulada()


class ConsultaSimulada:
    def __init__(self, banco):
        self.banco = banco

    def filter(self, condicao):
        self.banco.condicao = condicao
        return self

    def with_for_update(self):
        self.banco.bloqueios += 1
        return self

    def first(self):
        if self.banco.erro is not None:
            raise self.banco.erro
        return self.banco.reserva


class BancoSimulado:
    def __init__(self, reserva=None, erro=None, erro_rollback=None):
        self.reserva = reserva
        self.erro = erro
        self.erro_rollback = erro_rollback
        self.consultas = 0
        self.bloqueios = 0
        self.rollbacks = 0
        self.commits = 0
        self.condicao = None

    def query(self, modelo):
        assert modelo is ModeloSimulado
        self.consultas += 1
        return ConsultaSimulada(self)

    def rollback(self):
        self.rollbacks += 1
        if self.erro_rollback is not None:
            raise self.erro_rollback

    def commit(self):
        self.commits += 1


def criar_reserva(**alteracoes):
    valores = dict(
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint=FINGERPRINT,
        estado="reservado",
        stripe_checkout_session_id=None,
    )
    valores.update(alteracoes)
    return SimpleNamespace(**valores)


def ler(banco, **alteracoes):
    dados = dict(
        db=banco,
        modelo=ModeloSimulado,
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint=FINGERPRINT,
        conferir_reserva=conferir,
    )
    dados.update(alteracoes)
    return consultar(**dados)


@pytest.mark.parametrize(
    "registro,esperado",
    [
        (criar_reserva(), "reutilizacao_compativel"),
        (
            criar_reserva(
                estado="sessao_criada",
                stripe_checkout_session_id="cs_123",
            ),
            "recuperar_sessao",
        ),
        (
            criar_reserva(payload_fingerprint="b" * 64),
            "bloquear",
        ),
        (
            criar_reserva(tentativa_id="outra"),
            "bloquear",
        ),
        (
            criar_reserva(barbearia_id=16),
            "bloquear",
        ),
        (None, "reserva_ausente"),
    ],
)
def test_leitura_com_bloqueio(registro, esperado):
    banco = BancoSimulado(reserva=registro)

    assert ler(banco) == esperado
    assert banco.consultas == 1
    assert banco.bloqueios == 1
    assert banco.condicao == ("barbearia_id", 15)
    assert banco.commits == 0
    assert banco.rollbacks == 0


def test_fingerprint_recebido_divergente_bloqueia():
    banco = BancoSimulado(reserva=criar_reserva())

    assert ler(
        banco, payload_fingerprint="b" * 64
    ) == "bloquear"


def erro_sql(operacao):
    return OperationalError(
        operacao, {}, Exception("falha simulada")
    )


def test_erro_consulta_exige_rollback():
    banco = BancoSimulado(
        reserva=criar_reserva(),
        erro=erro_sql("SELECT"),
    )

    assert ler(banco) == "erro_persistencia"
    assert banco.rollbacks == 1
    assert banco.commits == 0


def test_erro_rollback_tambem_bloqueia():
    banco = BancoSimulado(
        erro=erro_sql("SELECT"),
        erro_rollback=erro_sql("ROLLBACK"),
    )

    assert ler(banco) == "erro_persistencia"
    assert banco.rollbacks == 1


@pytest.mark.parametrize(
    "empresa",
    [None, 0, -1, True, "15"],
)
def test_empresa_invalida_nao_consulta(empresa):
    banco = BancoSimulado()

    assert ler(
        banco, barbearia_id=empresa
    ) == "bloquear"

    assert banco.consultas == 0


def test_modelo_incorreto_nao_consulta():
    banco = BancoSimulado()
    outro = SimpleNamespace(__tablename__="outra_tabela")

    assert ler(banco, modelo=outro) == "bloquear"
    assert banco.consultas == 0


def test_conferencia_ausente_nao_consulta():
    banco = BancoSimulado()

    assert ler(
        banco, conferir_reserva=None
    ) == "bloquear"

    assert banco.consultas == 0


def test_reserva_nao_e_modificada():
    registro = criar_reserva()
    anterior = vars(registro).copy()

    assert ler(BancoSimulado(reserva=registro)) == (
        "reutilizacao_compativel"
    )

    assert vars(registro) == anterior


def test_leitura_nao_confirma_pagamento_ou_cria_checkout():
    arvore = ast.parse(
        SERVICO.read_text(encoding="utf-8-sig")
    )
    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "consultar_reserva_checkout_persistida"
    )

    chamadas = {
        ast.unparse(no.func)
        for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
    }

    assert "db.commit" not in chamadas
    assert "stripe.checkout.Session.create" not in chamadas
    assert "stripe.checkout.Session.retrieve" not in chamadas
