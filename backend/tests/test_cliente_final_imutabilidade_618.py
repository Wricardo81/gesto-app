
from datetime import datetime, timezone

import pytest

from sqlalchemy import (
    create_engine,
    delete,
    event,
    insert,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

from cliente_final_schema_rascunho_616 import (
    documentos_616,
    metadata_616,
)
from cliente_final_imutabilidade_rascunho_618 import (
    instalar_travas_sqlite_618,
)


DATA = datetime(2026, 12, 1, tzinfo=timezone.utc)


@pytest.fixture
def engine_618():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    @event.listens_for(engine, "connect")
    def habilitar_fk(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as conexao:
        metadata_616.create_all(bind=conexao)
        instalar_travas_sqlite_618(conexao)

    try:
        yield engine
    finally:
        engine.dispose()


def criar(engine, estado="publicado"):
    with engine.begin() as conexao:
        resultado = conexao.execute(
            insert(documentos_616).values(
                tipo="termos_uso",
                versao="versao-618",
                hash_sha256="a" * 64,
                estado=estado,
                publicado_em=(
                    DATA if estado == "publicado" else None
                ),
            )
        )
        return resultado.inserted_primary_key[0]


def obter(engine, documento_id):
    with engine.connect() as conexao:
        return conexao.execute(
            select(documentos_616).where(
                documentos_616.c.id == documento_id
            )
        ).mappings().one()


def test_618_publicado_nao_permite_alterar_identidade(
    engine_618,
):
    documento_id = criar(engine_618)

    alteracoes = [
        {"hash_sha256": "b" * 64},
        {"versao": "outra-versao"},
        {"tipo": "politica_privacidade"},
        {"publicado_em": datetime(
            2026, 12, 2, tzinfo=timezone.utc
        )},
    ]

    for valores in alteracoes:
        with pytest.raises(IntegrityError):
            with engine_618.begin() as conexao:
                conexao.execute(
                    update(documentos_616)
                    .where(documentos_616.c.id == documento_id)
                    .values(**valores)
                )

    registro = obter(engine_618, documento_id)
    assert registro["hash_sha256"] == "a" * 64
    assert registro["versao"] == "versao-618"
    assert registro["estado"] == "publicado"


def test_618_publicado_nao_pode_ser_excluido(engine_618):
    documento_id = criar(engine_618)

    with pytest.raises(IntegrityError):
        with engine_618.begin() as conexao:
            conexao.execute(
                delete(documentos_616).where(
                    documentos_616.c.id == documento_id
                )
            )

    assert obter(engine_618, documento_id)["estado"] == "publicado"


def test_618_rascunho_editavel_e_publicavel(engine_618):
    documento_id = criar(engine_618, estado="rascunho")

    with engine_618.begin() as conexao:
        conexao.execute(
            update(documentos_616)
            .where(documentos_616.c.id == documento_id)
            .values(hash_sha256="c" * 64)
        )

    assert obter(engine_618, documento_id)[
        "hash_sha256"
    ] == "c" * 64

    with engine_618.begin() as conexao:
        conexao.execute(
            update(documentos_616)
            .where(documentos_616.c.id == documento_id)
            .values(estado="publicado", publicado_em=DATA)
        )

    registro = obter(engine_618, documento_id)
    assert registro["estado"] == "publicado"
    assert registro["hash_sha256"] == "c" * 64


def test_618_arquivado_permanece_imutavel(engine_618):
    documento_id = criar(engine_618)

    with engine_618.begin() as conexao:
        conexao.execute(
            update(documentos_616)
            .where(documentos_616.c.id == documento_id)
            .values(estado="arquivado")
        )

    assert obter(engine_618, documento_id)[
        "estado"
    ] == "arquivado"

    for valores in (
        {"estado": "publicado"},
        {"estado": "rascunho"},
        {"hash_sha256": "d" * 64},
    ):
        with pytest.raises(IntegrityError):
            with engine_618.begin() as conexao:
                conexao.execute(
                    update(documentos_616)
                    .where(documentos_616.c.id == documento_id)
                    .values(**valores)
                )

    with pytest.raises(IntegrityError):
        with engine_618.begin() as conexao:
            conexao.execute(
                delete(documentos_616).where(
                    documentos_616.c.id == documento_id
                )
            )

    registro = obter(engine_618, documento_id)
    assert registro["estado"] == "arquivado"
    assert registro["hash_sha256"] == "a" * 64
