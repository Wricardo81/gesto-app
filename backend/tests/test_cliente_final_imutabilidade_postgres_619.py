
import ast
from pathlib import Path

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from cliente_final_schema_rascunho_616 import (
    documentos_616,
)
from cliente_final_imutabilidade_postgres_rascunho_619 import (
    FUNCAO_619,
    TRIGGER_619,
    obter_ddl_postgres_619,
)


def normalizar(texto):
    return " ".join(texto.lower().split())


def test_619_ddl_postgresql_preparado():
    definicoes = obter_ddl_postgres_619()

    assert len(definicoes) == 2

    resultado = [
        str(objeto.compile(dialect=postgresql.dialect()))
        for objeto in definicoes
    ]

    assert "CREATE OR REPLACE FUNCTION" in resultado[0]
    assert "RETURNS trigger" in resultado[0]
    assert "LANGUAGE plpgsql" in resultado[0]
    assert "CREATE TRIGGER" in resultado[1]
    assert "BEFORE UPDATE OR DELETE" in resultado[1]

    tabela = str(
        CreateTable(documentos_616).compile(
            dialect=postgresql.dialect()
        )
    )

    assert "cliente_final_documentos_versoes" in tabela


def test_619_identidade_e_hash_protegidos():
    sql = normalizar(FUNCAO_619)

    for campo in (
        "tipo",
        "versao",
        "hash_sha256",
        "publicado_em",
    ):
        assert (
            "new." + campo
            + " is distinct from old." + campo
        ) in sql

    assert "old.estado in ('publicado', 'arquivado')" in sql
    assert "raise exception" in sql
    assert "return new" in sql


def test_619_arquivamento_e_exclusao_protegidos():
    funcao = normalizar(FUNCAO_619)
    trigger = normalizar(TRIGGER_619)

    assert "tg_op = 'delete'" in funcao
    assert "return old" in funcao
    assert "old.estado = 'publicado'" in funcao
    assert (
        "new.estado not in ('publicado', 'arquivado')"
    ) in funcao
    assert "old.estado = 'arquivado'" in funcao
    assert "new.estado <> 'arquivado'" in funcao

    assert "before update or delete" in trigger
    assert "for each row" in trigger
    assert (
        "execute function cf_proteger_documentos_619()"
    ) in trigger


def test_619_sem_execucao_automatica():
    import cliente_final_imutabilidade_postgres_rascunho_619 as modulo

    caminho = Path(modulo.__file__)
    arvore = ast.parse(
        caminho.read_text(encoding="ascii")
    )

    permitido = (
        ast.Import,
        ast.ImportFrom,
        ast.FunctionDef,
        ast.Expr,
        ast.Assign,
    )

    assert all(
        isinstance(node, permitido)
        for node in arvore.body
    )

    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in (
            "execute",
            "connect",
            "begin",
            "create_all",
        )
        for node in ast.walk(arvore)
    )

    assert "DROP TABLE" not in FUNCAO_619.upper()
    assert "DROP TABLE" not in TRIGGER_619.upper()
    assert "DATABASE_URL" not in caminho.read_text(
        encoding="ascii"
    )
