"""
Testes do CAS da reserva Stripe.

Somente compilacao SQL. Nenhum banco ou Stripe real.
"""

from datetime import datetime, timezone
from pathlib import Path
import ast

import pytest
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_cas.py"
)

arvore = ast.parse(ARQUIVO.read_text(encoding="utf-8-sig"))
ambiente = {}

exec(
    compile(arvore, str(ARQUIVO), "exec"),
    ambiente,
)

montar = ambiente["montar_update_sessao_reserva_checkout"]


@pytest.fixture
def tabela():
    metadata = sa.MetaData()
    return sa.Table(
        "stripe_checkout_reservas",
        metadata,
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("barbearia_id", sa.Integer),
        sa.Column("tentativa_id", sa.String(64)),
        sa.Column("estado", sa.String(24)),
        sa.Column("stripe_checkout_session_id", sa.String),
        sa.Column("atualizado_em", sa.DateTime),
    )


@pytest.fixture
def dados(tabela):
    return {
        "tabela": tabela,
        "barbearia_id": 15,
        "tentativa_id": "tentativa_001",
        "sessao_id": "cs_teste_123",
        "agora_utc": datetime(
            2026, 10, 26, 18, 0,
            tzinfo=timezone.utc,
        ),
    }


def test_where_protege_tentativa_e_estado(dados):
    instrucao = montar(**dados)
    sql = str(
        instrucao.compile(dialect=postgresql.dialect())
    ).upper()

    assert "UPDATE STRIPE_CHECKOUT_RESERVAS" in sql
    assert "BARBEARIA_ID =" in sql
    assert "TENTATIVA_ID =" in sql
    assert "ESTADO =" in sql
    assert "STRIPE_CHECKOUT_SESSION_ID IS NULL" in sql
    assert "RETURNING STRIPE_CHECKOUT_RESERVAS.TENTATIVA_ID" in sql


def test_registra_sessao_e_estado(dados):
    compilado = montar(**dados).compile(
        dialect=postgresql.dialect()
    )
    parametros = compilado.params

    assert "cs_teste_123" in parametros.values()
    assert "sessao_criada" in parametros.values()
    assert "tentativa_001" in parametros.values()
    assert 15 in parametros.values()


def test_timestamp_convertido_para_utc(dados):
    compilado = montar(**dados).compile(
        dialect=postgresql.dialect()
    )
    assert datetime(2026, 10, 26, 18, 0) in (
        compilado.params.values()
    )


@pytest.mark.parametrize(
    "empresa",
    [None, 0, -1, True, "15"],
)
def test_empresa_invalida(dados, empresa):
    dados["barbearia_id"] = empresa
    with pytest.raises(ValueError):
        montar(**dados)


@pytest.mark.parametrize(
    "tentativa",
    [None, "", " ", " t1 ", "x" * 65],
)
def test_tentativa_invalida(dados, tentativa):
    dados["tentativa_id"] = tentativa
    with pytest.raises(ValueError):
        montar(**dados)


@pytest.mark.parametrize(
    "sessao",
    [None, "", " ", "cs_123 ", "outra_123", "cs_" + "x" * 255],
)
def test_sessao_invalida(dados, sessao):
    dados["sessao_id"] = sessao
    with pytest.raises(ValueError):
        montar(**dados)


def test_data_sem_timezone_bloqueada(dados):
    dados["agora_utc"] = datetime(2026, 10, 26, 18, 0)
    with pytest.raises(ValueError):
        montar(**dados)


def test_tabela_invalida_bloqueada(dados):
    dados["tabela"].name = "outra_tabela"
    with pytest.raises(ValueError):
        montar(**dados)


def test_repeticao_da_mesma_sessao_nao_gera_upsert(dados):
    sql = str(
        montar(**dados).compile(
            dialect=postgresql.dialect()
        )
    ).upper()

    assert "ON CONFLICT" not in sql
    assert "STRIPE_CHECKOUT_SESSION_ID IS NULL" in sql


def test_construtor_nao_executa_operacoes_externas():
    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "montar_update_sessao_reserva_checkout"
    )
    texto = ast.unparse(funcao)

    for proibido in (
        "db.execute",
        "db.commit",
        "stripe.checkout",
        "Session.create",
        "Session.retrieve",
    ):
        assert proibido not in texto

# BITSAGENDA_STRIPE_RESERVA_CAS_EXECUCAO_TESTES_V1

executar_cas = ambiente["executar_registro_sessao_reserva"]


class ResultadoCAS:
    def __init__(self, valor=None, erro=None):
        self.valor = valor
        self.erro = erro

    def scalar_one_or_none(self):
        if self.erro is not None:
            raise self.erro
        return self.valor


class BancoCAS:
    def __init__(
        self,
        retorno=None,
        erro_execute=None,
        erro_resultado=None,
        erro_commit=None,
        erro_rollback=None,
    ):
        self.retorno = retorno
        self.erro_execute = erro_execute
        self.erro_resultado = erro_resultado
        self.erro_commit = erro_commit
        self.erro_rollback = erro_rollback
        self.execucoes = 0
        self.commits = 0
        self.rollbacks = 0

    def execute(self, instrucao):
        self.execucoes += 1

        if self.erro_execute is not None:
            raise self.erro_execute

        return ResultadoCAS(
            valor=self.retorno,
            erro=self.erro_resultado,
        )

    def commit(self):
        self.commits += 1
        if self.erro_commit is not None:
            raise self.erro_commit

    def rollback(self):
        self.rollbacks += 1
        if self.erro_rollback is not None:
            raise self.erro_rollback


def erro_sql(operacao):
    from sqlalchemy.exc import OperationalError

    return OperationalError(
        operacao, {}, Exception("falha simulada")
    )


@pytest.mark.parametrize(
    "retorno,esperado,commits,rollbacks",
    [
        ("tentativa_001", "sessao_registrada", 1, 0),
        (None, "reserva_nao_atualizada", 0, 1),
        ("tentativa_antiga", "resultado_invalido", 0, 1),
    ],
)
def test_cas_execucao_transacional(
    dados, retorno, esperado, commits, rollbacks
):
    banco = BancoCAS(retorno=retorno)

    resultado = executar_cas(db=banco, **dados)

    assert resultado == esperado
    assert banco.execucoes == 1
    assert banco.commits == commits
    assert banco.rollbacks == rollbacks


def test_cas_erro_integridade_exige_rollback(dados):
    from sqlalchemy.exc import IntegrityError

    erro = IntegrityError(
        "UPDATE", {}, Exception("integridade simulada")
    )

    banco = BancoCAS(erro_execute=erro)

    assert executar_cas(
        db=banco, **dados
    ) == "erro_persistencia"

    assert banco.commits == 0
    assert banco.rollbacks == 1


def test_cas_erro_ao_ler_returning(dados):
    banco = BancoCAS(
        retorno="tentativa_001",
        erro_resultado=erro_sql("RETURNING"),
    )

    assert executar_cas(
        db=banco, **dados
    ) == "erro_persistencia"

    assert banco.commits == 0
    assert banco.rollbacks == 1


def test_cas_falha_commit_nao_confirma_registro(dados):
    banco = BancoCAS(
        retorno="tentativa_001",
        erro_commit=erro_sql("COMMIT"),
    )

    assert executar_cas(
        db=banco, **dados
    ) == "erro_persistencia"

    assert banco.commits == 1
    assert banco.rollbacks == 1


def test_cas_falha_rollback_tambem_bloqueia(dados):
    banco = BancoCAS(
        erro_execute=erro_sql("UPDATE"),
        erro_rollback=erro_sql("ROLLBACK"),
    )

    assert executar_cas(
        db=banco, **dados
    ) == "erro_persistencia"

    assert banco.commits == 0
    assert banco.rollbacks == 1


@pytest.mark.parametrize(
    "tentativa,sessao",
    [
        (None, "cs_teste_123"),
        ("", "cs_teste_123"),
        ("tentativa_001", None),
        ("tentativa_001", ""),
        ("tentativa_001", "sessao_invalida"),
    ],
)
def test_cas_entrada_invalida_nao_usa_banco(
    dados, tentativa, sessao
):
    dados["tentativa_id"] = tentativa
    dados["sessao_id"] = sessao

    banco = BancoCAS()

    with pytest.raises(ValueError):
        executar_cas(db=banco, **dados)

    assert banco.execucoes == 0
    assert banco.commits == 0
    assert banco.rollbacks == 0


def test_cas_servico_nao_chama_stripe():
    funcao = next(
        no for no in ast.parse(
            ARQUIVO.read_text(encoding="utf-8-sig")
        ).body
        if isinstance(no, ast.FunctionDef)
        and no.name == "executar_registro_sessao_reserva"
    )

    texto = ast.unparse(funcao)

    assert "Session.create" not in texto
    assert "Session.retrieve" not in texto
    assert "stripe.checkout" not in texto

# BITSAGENDA_STRIPE_CAS_SESSAO_ISOLADA_V1

import ast as _ast_iso_cas
from pathlib import Path as _Path_iso_cas

import pytest as _pytest_iso_cas


def _carregar_cas_isolado():
    caminho = (
        _Path_iso_cas(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_cas.py"
    )

    arvore = _ast_iso_cas.parse(
        caminho.read_text(encoding="utf-8-sig")
    )

    funcao = next(
        n for n in arvore.body
        if isinstance(n, _ast_iso_cas.FunctionDef)
        and n.name == "executar_registro_sessao_reserva_isolado"
    )

    modulo = _ast_iso_cas.Module(
        body=[funcao], type_ignores=[]
    )

    ambiente = {}

    exec(
        compile(
            _ast_iso_cas.fix_missing_locations(modulo),
            str(caminho),
            "exec",
        ),
        ambiente,
    )

    return ambiente["executar_registro_sessao_reserva_isolado"], ambiente


class _SessaoCasTeste:
    def __init__(self, falha_close=False):
        self.fechamentos = 0
        self.rollbacks = 0
        self.falha_close = falha_close

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.fechamentos += 1
        if self.falha_close:
            raise RuntimeError("Fechamento simulado")


def _executar_cas_isolado(
    retorno="sessao_registrada",
    falha_executor=False,
    falha_close=False,
):
    funcao, ambiente = _carregar_cas_isolado()

    comercial = _SessaoCasTeste()
    isolada = _SessaoCasTeste(falha_close=falha_close)
    chamadas = []

    def executor(**kwargs):
        chamadas.append(kwargs)
        if falha_executor:
            raise RuntimeError("Falha simulada")
        return retorno

    ambiente["executar_registro_sessao_reserva"] = executor

    resultado = funcao(
        abrir_sessao=lambda: isolada,
        db_comercial=comercial,
        tabela=object(),
        barbearia_id=15,
        tentativa_id="tentativa_001",
        sessao_id="cs_test_123",
        agora_utc=object(),
    )

    return resultado, comercial, isolada, chamadas


@_pytest_iso_cas.mark.parametrize(
    "retorno",
    [
        "sessao_registrada",
        "reserva_nao_atualizada",
        "resultado_invalido",
        "erro_persistencia",
    ],
)
def test_cas_isolado_fecha_sessao(retorno):
    resultado, comercial, isolada, chamadas = (
        _executar_cas_isolado(retorno=retorno)
    )

    assert resultado == retorno
    assert len(chamadas) == 1
    assert chamadas[0]["db"] is isolada
    assert chamadas[0]["sessao_id"] == "cs_test_123"
    assert isolada.fechamentos == 1
    assert comercial.fechamentos == 0


def test_cas_isolado_rejeita_sessao_comercial():
    funcao, ambiente = _carregar_cas_isolado()
    comercial = _SessaoCasTeste()
    chamadas = []

    ambiente["executar_registro_sessao_reserva"] = (
        lambda **kwargs: chamadas.append(kwargs)
    )

    resultado = funcao(
        abrir_sessao=lambda: comercial,
        db_comercial=comercial,
        tabela=object(),
        barbearia_id=15,
        tentativa_id="tentativa_001",
        sessao_id="cs_test_123",
        agora_utc=object(),
    )

    assert resultado == "erro_isolamento"
    assert chamadas == []
    assert comercial.fechamentos == 0


def test_cas_isolado_falha_executor():
    resultado, comercial, isolada, chamadas = (
        _executar_cas_isolado(falha_executor=True)
    )

    assert resultado == "erro_persistencia"
    assert isolada.rollbacks == 1
    assert isolada.fechamentos == 1
    assert comercial.fechamentos == 0


def test_cas_isolado_falha_close():
    resultado, comercial, isolada, chamadas = (
        _executar_cas_isolado(falha_close=True)
    )

    assert resultado == "erro_persistencia"
    assert isolada.fechamentos == 1
    assert comercial.fechamentos == 0
    assert len(chamadas) == 1


def test_cas_isolado_rejeita_resultado_desconhecido():
    resultado, comercial, isolada, _ = (
        _executar_cas_isolado(retorno="autorizar_stripe")
    )

    assert resultado == "erro_persistencia"
    assert isolada.fechamentos == 1
    assert comercial.fechamentos == 0


def test_cas_isolado_falha_abrir_sessao():
    funcao, ambiente = _carregar_cas_isolado()
    comercial = _SessaoCasTeste()

    ambiente["executar_registro_sessao_reserva"] = (
        lambda **kwargs: _pytest_iso_cas.fail(
            "Executor nao deveria ser chamado."
        )
    )

    def abrir():
        raise RuntimeError("Falha de conexao")

    resultado = funcao(
        abrir_sessao=abrir,
        db_comercial=comercial,
        tabela=object(),
        barbearia_id=15,
        tentativa_id="tentativa_001",
        sessao_id="cs_test_123",
        agora_utc=object(),
    )

    assert resultado == "erro_persistencia"
    assert comercial.fechamentos == 0


def test_cas_isolado_nao_executa_stripe():
    caminho = (
        _Path_iso_cas(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_cas.py"
    )

    arvore = _ast_iso_cas.parse(
        caminho.read_text(encoding="utf-8-sig")
    )

    funcao = next(
        n for n in arvore.body
        if isinstance(n, _ast_iso_cas.FunctionDef)
        and n.name == "executar_registro_sessao_reserva_isolado"
    )

    chamadas = {
        _ast_iso_cas.unparse(n.func)
        for n in _ast_iso_cas.walk(funcao)
        if isinstance(n, _ast_iso_cas.Call)
    }

    assert "stripe.checkout.Session.create" not in chamadas
    assert "db_comercial.commit" not in chamadas
