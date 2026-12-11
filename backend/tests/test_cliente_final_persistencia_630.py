
from pathlib import Path
import re

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from cliente_final_schema_rascunho_616 import (
    TABELAS_PROPOSTAS_616,
)


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "cliente_final_persistencia_rascunho_630.sql"
)


def texto():
    return ARQUIVO.read_text(encoding="ascii")


def test_630_tres_tabelas_presentes():
    sql = texto()

    for nome in (
        "cliente_final_documentos_versoes",
        "cliente_final_consentimentos",
        "cliente_final_comprovantes_usados",
    ):
        assert "CREATE TABLE " + nome in sql

    assert sql.count("CREATE TABLE") == 3


def test_630_cinco_indices_sem_duplicacao():
    sql = texto()

    nomes = re.findall(
        r"CREATE INDEX (ix_[a-z0-9_]+)",
        sql,
    )

    assert len(nomes) == 5
    assert len(set(nomes)) == 5
    assert "ix_cfc_conta_registrado_630" in nomes
    assert "ix_cfc_documento_630" in nomes
    assert "ix_cfu_conta_consumido_630" in nomes
    assert "ix_cfu_expira_630" in nomes


def test_630_chaves_e_restricoes_compiladas():
    sql = texto().upper()

    assert "PRIMARY KEY" in sql
    assert "FOREIGN KEY" in sql
    assert "REFERENCES CONTAS_CLIENTES_FINAIS" in sql
    assert "CHECK" in sql
    assert "UNIQUE" in sql
    assert len(TABELAS_PROPOSTAS_616) == 3

    for tabela in TABELAS_PROPOSTAS_616:
        ddl = str(
            CreateTable(tabela).compile(
                dialect=postgresql.dialect()
            )
        )

        # Correcao 630B-R1:
        # SQLAlchemy pode iniciar com quebra de linha.
        assert ddl.strip().upper().startswith(
            "CREATE TABLE"
        )


def test_630_rascunho_nao_finge_migration_pronta():
    sql = texto()

    assert "NAO EXECUTAR EM BANCO" in sql
    assert "c529vinculo26a" in sql
    assert "Triggers PostgreSQL" in sql
    assert "Downgrade seguro" in sql
    assert "limpeza permanece desabilitada" in sql

    comandos = re.findall(
        r"(?im)^\s*(DROP|DELETE|TRUNCATE|ALTER)\b",
        sql,
    )

    assert comandos == []
