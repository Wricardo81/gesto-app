
from sqlalchemy import (
    CheckConstraint,
    ForeignKeyConstraint,
    UniqueConstraint,
)
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.schema import CreateTable

from cliente_final_schema_rascunho_616 import (
    TABELAS_PROPOSTAS_616,
    documentos_616,
    consentimentos_616,
    comprovantes_616,
)


def test_616_tres_tabelas_compilam_postgresql():
    assert len(TABELAS_PROPOSTAS_616) == 3

    for tabela in TABELAS_PROPOSTAS_616:
        sql = str(
            CreateTable(tabela).compile(
                dialect=postgresql.dialect()
            )
        ).upper()

        assert "CREATE TABLE" in sql
        assert "PRIMARY KEY" in sql

    sql_consentimento = str(
        CreateTable(consentimentos_616).compile(
            dialect=postgresql.dialect()
        )
    ).upper()

    assert "TIMESTAMP WITH TIME ZONE" in sql_consentimento


def test_616_documentos_versionados_e_publicacao():
    unicas = {
        r.name
        for r in documentos_616.constraints
        if isinstance(r, UniqueConstraint)
    }

    checks = {
        r.name
        for r in documentos_616.constraints
        if isinstance(r, CheckConstraint)
    }

    assert "uq_cf_documento_tipo_versao_616" in unicas
    assert "uq_cf_documento_id_tipo_616" in unicas
    assert "ck_cf_documento_hash_616" in checks
    assert "ck_cf_documento_publicacao_616" in checks


def test_616_integridade_de_consentimento():
    fks = [
        r for r in consentimentos_616.constraints
        if isinstance(r, ForeignKeyConstraint)
    ]

    assert any(len(r.elements) == 2 for r in fks)

    checks = {
        r.name
        for r in consentimentos_616.constraints
        if isinstance(r, CheckConstraint)
    }

    assert "ck_cf_aceite_obrigatorio_616" in checks
    assert "ck_cf_origem_616" in checks

    assert consentimentos_616.c.registrado_em.type.timezone is True


def test_616_nonce_e_compatibilidade_sqlite():
    assert comprovantes_616.c.nonce_hash.primary_key
    assert comprovantes_616.c.expira_em.type.timezone is True
    assert comprovantes_616.c.consumido_em.type.timezone is True

    checks = {
        r.name
        for r in comprovantes_616.constraints
        if isinstance(r, CheckConstraint)
    }

    assert "ck_cf_nonce_hash_616" in checks
    assert "ck_cf_validade_616" in checks

    for tabela in TABELAS_PROPOSTAS_616:
        sql = str(
            CreateTable(tabela).compile(
                dialect=sqlite.dialect()
            )
        )
        assert "CREATE TABLE" in sql
