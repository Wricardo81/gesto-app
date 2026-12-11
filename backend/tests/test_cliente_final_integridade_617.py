
from datetime import datetime, timedelta, timezone

import pytest

from sqlalchemy import (
    create_engine,
    event,
    insert,
    select,
    func,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

from cliente_final_schema_rascunho_616 import (
    metadata_616,
    referencia_contas_616,
    documentos_616,
    consentimentos_616,
    comprovantes_616,
)


DATA = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)


@pytest.fixture
def engine_617():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    @event.listens_for(engine, "connect")
    def habilitar_fk(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    metadata_616.create_all(bind=engine)

    with engine.begin() as conexao:
        conexao.execute(
            insert(referencia_contas_616).values(id=1)
        )

    try:
        yield engine
    finally:
        engine.dispose()


def criar_documento(
    conexao,
    *,
    tipo="termos_uso",
    versao="teste-617",
):
    resultado = conexao.execute(
        insert(documentos_616).values(
            tipo=tipo,
            versao=versao,
            hash_sha256="a" * 64,
            estado="publicado",
            publicado_em=DATA,
        )
    )
    return resultado.inserted_primary_key[0]


def criar_consentimento(
    conexao,
    documento_id,
    *,
    tipo="termos_uso",
    aceito=True,
):
    return conexao.execute(
        insert(consentimentos_616).values(
            conta_cliente_id=1,
            documento_id=documento_id,
            tipo=tipo,
            aceito=aceito,
            origem="cadastro_web_teste",
            registrado_em=DATA,
        )
    )


def criar_comprovante(
    conexao,
    documento_id,
    *,
    nonce="a" * 64,
    inicio=DATA,
    fim=None,
):
    if fim is None:
        fim = inicio + timedelta(minutes=5)

    return conexao.execute(
        insert(comprovantes_616).values(
            nonce_hash=nonce,
            conta_cliente_id=1,
            documento_id=documento_id,
            emitido_em=inicio,
            expira_em=fim,
            consumido_em=inicio,
        )
    )


def contar(conexao, tabela):
    return conexao.scalar(
        select(func.count()).select_from(tabela)
    )


def test_617_fluxo_valido(engine_617):
    with engine_617.begin() as conexao:
        documento_id = criar_documento(conexao)
        criar_consentimento(conexao, documento_id)
        criar_comprovante(conexao, documento_id)

    with engine_617.connect() as conexao:
        assert contar(conexao, documentos_616) == 1
        assert contar(conexao, consentimentos_616) == 1
        assert contar(conexao, comprovantes_616) == 1


def test_617_rejeita_tipo_incompatvel(engine_617):
    with engine_617.begin() as conexao:
        documento_id = criar_documento(conexao)

    with pytest.raises(IntegrityError):
        with engine_617.begin() as conexao:
            criar_consentimento(
                conexao,
                documento_id,
                tipo="politica_privacidade",
            )

    with engine_617.connect() as conexao:
        assert contar(conexao, consentimentos_616) == 0


def test_617_rejeita_aceite_obrigatorio_falso(engine_617):
    with engine_617.begin() as conexao:
        documento_id = criar_documento(conexao)

    with pytest.raises(IntegrityError):
        with engine_617.begin() as conexao:
            criar_consentimento(
                conexao,
                documento_id,
                aceito=False,
            )

    with engine_617.connect() as conexao:
        assert contar(conexao, consentimentos_616) == 0


def test_617_comprovante_duplicado_e_validade(engine_617):
    with engine_617.begin() as conexao:
        documento_id = criar_documento(conexao)
        criar_comprovante(conexao, documento_id)

    with pytest.raises(IntegrityError):
        with engine_617.begin() as conexao:
            criar_comprovante(conexao, documento_id)

    with pytest.raises(IntegrityError):
        with engine_617.begin() as conexao:
            criar_comprovante(
                conexao,
                documento_id,
                nonce="b" * 64,
                fim=DATA - timedelta(seconds=1),
            )

    with engine_617.connect() as conexao:
        assert contar(conexao, comprovantes_616) == 1


def test_617_rollback_integral(engine_617):
    with pytest.raises(RuntimeError):
        with engine_617.begin() as conexao:
            documento_id = criar_documento(conexao)
            criar_consentimento(conexao, documento_id)
            criar_comprovante(conexao, documento_id)
            raise RuntimeError("Falha simulada antes do commit")

    with engine_617.connect() as conexao:
        assert contar(conexao, documentos_616) == 0
        assert contar(conexao, consentimentos_616) == 0
        assert contar(conexao, comprovantes_616) == 0
