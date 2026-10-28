"""
BITSAGENDA_STRIPE_RESERVA_MODELO_TESTES_V1

Testa o modelo real por AST e SQLAlchemy.
Nao cria tabelas e nao acessa banco de dados.
"""

import ast
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import declarative_base


MODELO = (
    Path(__file__).resolve().parents[1]
    / "models.py"
)

arvore = ast.parse(
    MODELO.read_text(encoding="utf-8-sig")
)

classes = [
    no for no in arvore.body
    if isinstance(no, ast.ClassDef)
    and no.name == "ReservaCheckoutStripe"
]

assert len(classes) == 1

Base = declarative_base()

ambiente = {
    "Base": Base,
    "Column": Column,
    "Integer": Integer,
    "String": String,
    "DateTime": DateTime,
    "ForeignKey": ForeignKey,
    "UniqueConstraint": UniqueConstraint,
    "datetime": datetime,
    "UTC": UTC,
}

exec(
    compile(
        ast.fix_missing_locations(
            ast.Module(body=classes, type_ignores=[])
        ),
        str(MODELO),
        "exec",
    ),
    ambiente,
)

Reserva = ambiente["ReservaCheckoutStripe"]
tabela = Reserva.__table__


def test_nome_da_tabela():
    assert tabela.name == "stripe_checkout_reservas"


def test_campos_obrigatorios():
    esperados = {
        "id",
        "barbearia_id",
        "tentativa_id",
        "payload_fingerprint",
        "estado",
        "stripe_checkout_session_id",
        "criado_em",
        "atualizado_em",
        "expira_em",
    }

    assert esperados == set(tabela.columns.keys())


def test_empresa_obrigatoria():
    assert tabela.c.barbearia_id.nullable is False


def test_tentativa_obrigatoria():
    assert tabela.c.tentativa_id.nullable is False


def test_estado_obrigatorio():
    assert tabela.c.estado.nullable is False


def test_unicidade_por_empresa():
    restricoes = [
        restricao
        for restricao in tabela.constraints
        if isinstance(restricao, UniqueConstraint)
    ]

    assert any(
        {coluna.name for coluna in restricao.columns}
        == {"barbearia_id"}
        for restricao in restricoes
    )


def test_unicidade_da_tentativa():
    restricoes = [
        restricao
        for restricao in tabela.constraints
        if isinstance(restricao, UniqueConstraint)
    ]

    assert any(
        {coluna.name for coluna in restricao.columns}
        == {"tentativa_id"}
        for restricao in restricoes
    )


def test_referencia_para_empresa():
    chaves = tabela.c.barbearia_id.foreign_keys

    assert len(chaves) == 1
    assert next(iter(chaves)).target_fullname == "barbearias.id"


def test_sessao_stripe_opcional():
    assert tabela.c.stripe_checkout_session_id.nullable is True


def test_expiracao_opcional():
    assert tabela.c.expira_em.nullable is True


def test_estado_inicial_nao_confirma_pagamento():
    assert tabela.c.estado.default.arg == "reservado"
    assert "plano_ativo" not in tabela.columns
    assert "status_pagamento" not in tabela.columns


def test_campos_temporais():
    assert tabela.c.criado_em.default is not None
    assert tabela.c.atualizado_em.default is not None
    assert tabela.c.atualizado_em.onupdate is not None


def test_modelo_nao_executa_operacoes_externas():
    codigo = ast.unparse(classes[0])

    for termo in (
        "Session.create",
        "Session.retrieve",
        "db.commit",
        "db.execute",
        "stripe.checkout",
    ):
        assert termo not in codigo


def test_fingerprint_obrigatorio():
    coluna = tabela.c.payload_fingerprint
    assert coluna.nullable is False
    assert coluna.type.length == 64


def test_fingerprint_nao_tem_valor_automatico():
    coluna = tabela.c.payload_fingerprint
    assert coluna.default is None
    assert coluna.server_default is None


def test_fingerprint_nao_e_comprovante_de_pagamento():
    coluna = tabela.c.payload_fingerprint
    assert coluna.name == "payload_fingerprint"
    assert "status_pagamento" not in tabela.columns
    assert "plano_ativo" not in tabela.columns

# BITSAGENDA_UNICIDADE_SESSAO_STRIPE_V1

import ast as _ast_uni
from pathlib import Path as _Path_uni


def _restricoes_checkout_ast():
    raiz = _Path_uni(__file__).resolve().parents[1]

    modelo = _ast_uni.parse(
        (raiz / "models.py").read_text(encoding="utf-8-sig")
    )
    migration = _ast_uni.parse(
        (
            raiz / "migrations" / "versions"
            / "f22a10b2026l_cria_reservas_checkout_stripe.py"
        ).read_text(encoding="utf-8-sig")
    )

    classe = next(
        n for n in modelo.body
        if isinstance(n, _ast_uni.ClassDef)
        and n.name == "ReservaCheckoutStripe"
    )
    atribuicao = next(
        n for n in classe.body
        if isinstance(n, _ast_uni.Assign)
        and any(
            isinstance(a, _ast_uni.Name)
            and a.id == "__table_args__"
            for a in n.targets
        )
    )

    upgrade = next(
        n for n in migration.body
        if isinstance(n, _ast_uni.FunctionDef)
        and n.name == "upgrade"
    )
    criacao = next(
        n for n in _ast_uni.walk(upgrade)
        if isinstance(n, _ast_uni.Call)
        and _ast_uni.unparse(n.func) == "op.create_table"
    )

    def extrair(nos, construtor):
        dados = {}
        for n in nos:
            if not isinstance(n, _ast_uni.Call):
                continue
            if _ast_uni.unparse(n.func) != construtor:
                continue
            campos = tuple(
                a.value for a in n.args
                if isinstance(a, _ast_uni.Constant)
            )
            nome = next(
                (
                    kw.value.value
                    for kw in n.keywords
                    if kw.arg == "name"
                    and isinstance(kw.value, _ast_uni.Constant)
                ),
                None,
            )
            dados[campos] = nome
        return dados

    return (
        extrair(atribuicao.value.elts, "UniqueConstraint"),
        extrair(criacao.args[1:], "sa.UniqueConstraint"),
    )


def test_tres_unicidades_identicas_no_modelo_e_migration():
    orm, migration = _restricoes_checkout_ast()

    assert orm == migration

    assert set(orm) == {
        ("barbearia_id",),
        ("tentativa_id",),
        ("stripe_checkout_session_id",),
    }


def test_sessao_stripe_tem_constraint_nomeada():
    orm, migration = _restricoes_checkout_ast()

    esperado = "uq_stripe_checkout_reserva_sessao"

    assert orm[("stripe_checkout_session_id",)] == esperado
    assert migration[("stripe_checkout_session_id",)] == esperado


def test_reserva_continua_com_identidade_unica():
    orm, migration = _restricoes_checkout_ast()

    for campo in ("barbearia_id", "tentativa_id"):
        assert (campo,) in orm
        assert (campo,) in migration
