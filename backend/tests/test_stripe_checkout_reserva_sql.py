"""
Testes do INSERT atomico da reserva Stripe.

Compilam SQL PostgreSQL sem acessar banco.
"""

import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


SERVICO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_sql.py"
)

arvore = ast.parse(
    SERVICO.read_text(encoding="utf-8-sig")
)

funcoes = [
    no for no in arvore.body
    if isinstance(no, ast.FunctionDef)
    and no.name == "montar_insert_reserva_checkout"
]

assert len(funcoes) == 1

ambiente = {}

exec(
    compile(
        ast.fix_missing_locations(
            ast.Module(body=arvore.body, type_ignores=[])
        ),
        str(SERVICO),
        "exec",
    ),
    ambiente,
)

montar = ambiente["montar_insert_reserva_checkout"]


@pytest.fixture
def tabela():
    metadata = sa.MetaData()

    return sa.Table(
        "stripe_checkout_reservas",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("barbearia_id", sa.Integer),
        sa.Column("tentativa_id", sa.String(64)),
        sa.Column("payload_fingerprint", sa.String(64)),
        sa.Column("estado", sa.String(24)),
        sa.Column("criado_em", sa.DateTime),
        sa.Column("atualizado_em", sa.DateTime),
        sa.Column("expira_em", sa.DateTime),
    )


@pytest.fixture
def dados(tabela):
    agora = datetime(
        2026, 10, 26, 18, 0,
        tzinfo=timezone.utc,
    )

    return {
        "tabela": tabela,
        "barbearia_id": 15,
        "tentativa_id": "tentativa_001",
        "payload_fingerprint": "a" * 64,
        "agora_utc": agora,
        "expira_em_utc": agora + timedelta(minutes=10),
    }


def test_insert_postgresql_com_conflito_por_empresa(dados):
    instrucao = montar(**dados)

    sql = str(
        instrucao.compile(dialect=postgresql.dialect())
    ).upper()

    assert "INSERT INTO STRIPE_CHECKOUT_RESERVAS" in sql
    assert "ON CONFLICT (BARBEARIA_ID) DO NOTHING" in sql
    assert "RETURNING STRIPE_CHECKOUT_RESERVAS.TENTATIVA_ID" in sql


def test_valores_da_reserva(dados):
    compilado = montar(**dados).compile(
        dialect=postgresql.dialect()
    )

    parametros = compilado.params

    assert parametros["barbearia_id"] == 15
    assert parametros["tentativa_id"] == "tentativa_001"
    assert parametros["estado"] == "reservado"
    assert parametros["criado_em"] == datetime(
        2026, 10, 26, 18, 0
    )
    assert parametros["atualizado_em"] == datetime(
        2026, 10, 26, 18, 0
    )
    assert parametros["expira_em"] == datetime(
        2026, 10, 26, 18, 10
    )


@pytest.mark.parametrize(
    "identificador",
    [None, 0, -1, True, "15"],
)
def test_empresa_invalida(dados, identificador):
    dados["barbearia_id"] = identificador

    with pytest.raises(ValueError):
        montar(**dados)


@pytest.mark.parametrize(
    "tentativa",
    [None, "", " ", " " + "x" * 65, " t1 "],
)
def test_tentativa_invalida(dados, tentativa):
    dados["tentativa_id"] = tentativa

    with pytest.raises(ValueError):
        montar(**dados)


def test_expiracao_igual_ao_inicio_bloqueada(dados):
    dados["expira_em_utc"] = dados["agora_utc"]

    with pytest.raises(ValueError):
        montar(**dados)


def test_expiracao_anterior_bloqueada(dados):
    dados["expira_em_utc"] = (
        dados["agora_utc"] - timedelta(seconds=1)
    )

    with pytest.raises(ValueError):
        montar(**dados)


def test_data_sem_fuso_bloqueada(dados):
    dados["agora_utc"] = dados[
        "agora_utc"
    ].replace(tzinfo=None)

    with pytest.raises(ValueError):
        montar(**dados)


def test_tabela_errada_bloqueada(dados):
    dados["tabela"].name = "outra_tabela"

    with pytest.raises(ValueError):
        montar(**dados)


def test_construtor_nao_executa_banco_ou_stripe():
    codigo = ast.unparse(funcoes[0])

    for proibido in (
        "db.execute",
        "db.commit",
        "db.flush",
        "Session.create",
        "stripe.checkout",
    ):
        assert proibido not in codigo

# BITSAGENDA_STRIPE_RESERVA_EXECUCAO_TESTES_V1

executar_reserva = ambiente["executar_reserva_checkout"]


class ResultadoSimulado:
    def __init__(self, valor):
        self.valor = valor

    def scalar_one_or_none(self):
        return self.valor


class BancoSimulado:
    def __init__(
        self,
        retorno=None,
        falha_execute=None,
        falha_commit=None,
    ):
        self.retorno = retorno
        self.falha_execute = falha_execute
        self.falha_commit = falha_commit
        self.execucoes = 0
        self.commits = 0
        self.rollbacks = 0
        self.instrucao = None

    def execute(self, instrucao):
        self.execucoes += 1
        self.instrucao = instrucao

        if self.falha_execute is not None:
            raise self.falha_execute

        return ResultadoSimulado(self.retorno)

    def commit(self):
        self.commits += 1

        if self.falha_commit is not None:
            raise self.falha_commit

    def rollback(self):
        self.rollbacks += 1


@pytest.mark.parametrize(
    "retorno,esperado,commits,rollbacks",
    [
        ("tentativa_001", "reserva_conquistada", 1, 0),
        (None, "reserva_existente", 0, 1),
        ("outra_tentativa", "resultado_invalido", 0, 1),
    ],
)
def test_execucao_reserva_transacional(
    dados, retorno, esperado, commits, rollbacks
):
    banco = BancoSimulado(retorno=retorno)

    resultado = executar_reserva(
        db=banco,
        **dados,
    )

    assert resultado == esperado
    assert banco.execucoes == 1
    assert banco.commits == commits
    assert banco.rollbacks == rollbacks
    assert banco.instrucao is not None


def test_falha_integridade_gera_rollback(dados):
    from sqlalchemy.exc import IntegrityError

    erro = IntegrityError(
        "INSERT",
        {},
        Exception("violacao de unicidade"),
    )

    banco = BancoSimulado(falha_execute=erro)

    assert executar_reserva(
        db=banco, **dados
    ) == "erro_persistencia"

    assert banco.commits == 0
    assert banco.rollbacks == 1


def test_falha_commit_nao_confirma_reserva(dados):
    from sqlalchemy.exc import OperationalError

    erro = OperationalError(
        "COMMIT",
        {},
        Exception("conexao interrompida"),
    )

    banco = BancoSimulado(
        retorno="tentativa_001",
        falha_commit=erro,
    )

    assert executar_reserva(
        db=banco, **dados
    ) == "erro_persistencia"

    assert banco.commits == 1
    assert banco.rollbacks == 1


@pytest.mark.parametrize(
    "tentativa",
    ["", None, " tentativa_invalida "],
)
def test_dados_invalidos_nao_acessam_banco(dados, tentativa):
    dados["tentativa_id"] = tentativa
    banco = BancoSimulado()

    with pytest.raises(ValueError):
        executar_reserva(db=banco, **dados)

    assert banco.execucoes == 0
    assert banco.commits == 0
    assert banco.rollbacks == 0


def test_execucao_nao_chama_stripe():
    funcao = next(
        no for no in ast.parse(
            SERVICO.read_text(encoding="utf-8-sig")
        ).body
        if isinstance(no, ast.FunctionDef)
        and no.name == "executar_reserva_checkout"
    )

    codigo = ast.unparse(funcao)

    assert "stripe.checkout" not in codigo
    assert "Session.create" not in codigo
    assert "Session.retrieve" not in codigo

# BITSAGENDA_STRIPE_RESERVA_INSERT_FINGERPRINT_TESTES_V1

def test_insert_exige_fingerprint(dados):
    instrucao = montar(**dados)

    from sqlalchemy.dialects import postgresql

    compilado = instrucao.compile(
        dialect=postgresql.dialect()
    )

    assert compilado.params["payload_fingerprint"] == "a" * 64
    assert "payload_fingerprint" in str(compilado).lower()


@pytest.mark.parametrize(
    "invalido",
    [
        None,
        "",
        " ",
        "a" * 63,
        "a" * 65,
        "A" * 64,
        "g" * 64,
        "0x" + "a" * 62,
        123,
        True,
    ],
)
def test_fingerprint_invalido_nao_monta_insert(
    dados, invalido
):
    dados["payload_fingerprint"] = invalido

    with pytest.raises(ValueError):
        montar(**dados)


def test_fingerprint_invalido_nao_acessa_banco(dados):
    dados["payload_fingerprint"] = "invalido"
    banco = BancoSimulado()

    with pytest.raises(ValueError):
        executar_reserva(db=banco, **dados)

    assert banco.execucoes == 0
    assert banco.commits == 0
    assert banco.rollbacks == 0


@pytest.mark.parametrize(
    "fingerprint",
    [
        "0" * 64,
        "a" * 64,
        "0123456789abcdef" * 4,
    ],
)
def test_fingerprint_hexadecimal_valido(
    dados, fingerprint
):
    dados["payload_fingerprint"] = fingerprint

    instrucao = montar(**dados)

    assert (
        instrucao.compile().params["payload_fingerprint"]
        == fingerprint
    )


def test_fingerprint_diferente_produz_parametro_diferente(dados):
    primeira = montar(**dados).compile().params

    dados["payload_fingerprint"] = "b" * 64
    segunda = montar(**dados).compile().params

    assert (
        primeira["payload_fingerprint"]
        != segunda["payload_fingerprint"]
    )


def test_conflito_por_empresa_continua_protegido(dados):
    from sqlalchemy.dialects import postgresql

    sql = str(
        montar(**dados).compile(
            dialect=postgresql.dialect()
        )
    ).upper()

    assert "ON CONFLICT (BARBEARIA_ID) DO NOTHING" in sql
    assert "RETURNING" in sql

# BITSAGENDA_STRIPE_RESERVA_SESSAO_ISOLADA_TESTES_V1

import ast as _ast_iso
from pathlib import Path as _Path_iso

import pytest as _pytest_iso


def _carregar_isolamento():
    caminho = (
        _Path_iso(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_sql.py"
    )

    arvore = _ast_iso.parse(
        caminho.read_text(encoding="utf-8-sig")
    )

    funcao = next(
        no for no in arvore.body
        if isinstance(no, _ast_iso.FunctionDef)
        and no.name == "executar_reserva_checkout_isolada"
    )

    ambiente = {}
    exec(
        compile(
            _ast_iso.fix_missing_locations(
                _ast_iso.Module(
                    body=[funcao],
                    type_ignores=[],
                )
            ),
            str(caminho),
            "exec",
        ),
        ambiente,
    )

    return ambiente["executar_reserva_checkout_isolada"], ambiente


class _SessaoIsolada:
    def __init__(self, erro_close=False):
        self.fechamentos = 0
        self.rollbacks = 0
        self.erro_close = erro_close

    def close(self):
        self.fechamentos += 1
        if self.erro_close:
            raise RuntimeError("close simulado")

    def rollback(self):
        self.rollbacks += 1


def _executar_cenario(
    resultado="reserva_conquistada",
    sessao=None,
    falha_executor=False,
):
    funcao, ambiente = _carregar_isolamento()

    comercial = _SessaoIsolada()
    isolada = sessao if sessao is not None else _SessaoIsolada()
    chamadas = []

    def executor(**kwargs):
        chamadas.append(kwargs)

        if falha_executor:
            raise RuntimeError("falha simulada")

        return resultado

    ambiente["executar_reserva_checkout"] = executor

    decisao = funcao(
        abrir_sessao=lambda: isolada,
        db_comercial=comercial,
        tabela=object(),
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint="a" * 64,
        agora_utc=object(),
        expira_em_utc=object(),
    )

    return decisao, isolada, comercial, chamadas


@_pytest_iso.mark.parametrize(
    "retorno",
    [
        "reserva_conquistada",
        "reserva_existente",
        "resultado_invalido",
        "erro_persistencia",
    ],
)
def test_reserva_isolada_fecha_sessao(retorno):
    decisao, isolada, comercial, chamadas = (
        _executar_cenario(resultado=retorno)
    )

    assert decisao == retorno
    assert isolada.fechamentos == 1
    assert comercial.fechamentos == 0
    assert chamadas[0]["db"] is isolada
    assert chamadas[0]["payload_fingerprint"] == "a" * 64


def test_fabrica_nao_pode_retornar_sessao_comercial():
    funcao, ambiente = _carregar_isolamento()
    comercial = _SessaoIsolada()

    chamadas = []
    ambiente["executar_reserva_checkout"] = (
        lambda **kwargs: chamadas.append(kwargs)
    )

    resultado = funcao(
        abrir_sessao=lambda: comercial,
        db_comercial=comercial,
        tabela=object(),
        barbearia_id=15,
        tentativa_id="t1",
        payload_fingerprint="a" * 64,
        agora_utc=object(),
        expira_em_utc=object(),
    )

    assert resultado == "erro_isolamento"
    assert comercial.fechamentos == 0
    assert chamadas == []


def test_falha_executor_fecha_sessao():
    resultado, isolada, comercial, chamadas = (
        _executar_cenario(falha_executor=True)
    )

    assert resultado == "erro_persistencia"
    assert isolada.rollbacks == 1
    assert isolada.fechamentos == 1
    assert comercial.fechamentos == 0


def test_falha_close_nao_confirma_reserva():
    isolada = _SessaoIsolada(erro_close=True)

    resultado, _, comercial, chamadas = _executar_cenario(
        sessao=isolada,
    )

    assert resultado == "erro_persistencia"
    assert isolada.fechamentos == 1
    assert comercial.fechamentos == 0
    assert len(chamadas) == 1


def test_resultado_inesperado_e_conservador():
    resultado, isolada, _, _ = _executar_cenario(
        resultado="autorizar_stripe",
    )

    assert resultado == "erro_persistencia"
    assert isolada.fechamentos == 1


def test_falha_ao_abrir_sessao():
    funcao, ambiente = _carregar_isolamento()
    ambiente["executar_reserva_checkout"] = (
        lambda **kwargs: _pytest_iso.fail(
            "Nao deveria executar reserva."
        )
    )

    def abrir():
        raise RuntimeError("Banco indisponivel")

    comercial = _SessaoIsolada()

    resultado = funcao(
        abrir_sessao=abrir,
        db_comercial=comercial,
        tabela=object(),
        barbearia_id=15,
        tentativa_id="t1",
        payload_fingerprint="a" * 64,
        agora_utc=object(),
        expira_em_utc=object(),
    )

    assert resultado == "erro_persistencia"
    assert comercial.fechamentos == 0


def test_executor_isolado_nao_chama_stripe():
    caminho = (
        _Path_iso(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_sql.py"
    )
    arvore = _ast_iso.parse(
        caminho.read_text(encoding="utf-8-sig")
    )
    funcao = next(
        no for no in arvore.body
        if isinstance(no, _ast_iso.FunctionDef)
        and no.name == "executar_reserva_checkout_isolada"
    )
    chamadas = {
        _ast_iso.unparse(no.func)
        for no in _ast_iso.walk(funcao)
        if isinstance(no, _ast_iso.Call)
    }
    assert "stripe.checkout.Session.create" not in chamadas
    assert "db_comercial.commit" not in chamadas
