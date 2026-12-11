
from datetime import datetime, timezone
import hashlib

import pytest

from sqlalchemy import (
    create_engine,
    event,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.pool import StaticPool

from cliente_final_schema_rascunho_616 import (
    metadata_616,
    referencia_contas_616,
    documentos_616,
    consentimentos_616,
)

from cliente_final_imutabilidade_rascunho_618 import (
    instalar_travas_sqlite_618,
)

from cliente_final_aceite_documental_rascunho_620 import (
    DocumentoNaoElegivel620,
    registrar_aceite_documental_620,
)


TEXTO = "Termos do cliente - texto de teste 620."
DATA = datetime(2026, 12, 1, tzinfo=timezone.utc)


@pytest.fixture
def ambiente_620():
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
        conexao.execute(
            insert(referencia_contas_616).values(id=1)
        )

    try:
        yield engine
    finally:
        engine.dispose()


def publicar(
    engine,
    *,
    estado="publicado",
    tipo="termos_uso",
    texto=TEXTO,
):
    with engine.begin() as conexao:
        resultado = conexao.execute(
            insert(documentos_616).values(
                tipo=tipo,
                versao="v620",
                hash_sha256=hashlib.sha256(
                    texto.encode("utf-8")
                ).hexdigest(),
                estado=estado,
                publicado_em=(
                    DATA if estado == "publicado" else None
                ),
            )
        )
        return resultado.inserted_primary_key[0]


def aceitar(conexao, documento_id, **alteracoes):
    dados = {
        "conexao": conexao,
        "conta_cliente_id": 1,
        "documento_id": documento_id,
        "tipo": "termos_uso",
        "versao": "v620",
        "conteudo_apresentado": TEXTO,
        "origem": "teste_620",
    }
    dados.update(alteracoes)
    return registrar_aceite_documental_620(**dados)


def contar(engine):
    with engine.connect() as conexao:
        return conexao.scalar(
            select(func.count()).select_from(
                consentimentos_616
            )
        )


def test_620_aceite_publicado_com_hash_correto(
    ambiente_620,
):
    documento_id = publicar(ambiente_620)

    with ambiente_620.begin() as conexao:
        aceite_id = aceitar(conexao, documento_id)

    assert aceite_id > 0
    assert contar(ambiente_620) == 1


def test_620_conteudo_divergente_rejeitado(
    ambiente_620,
):
    documento_id = publicar(ambiente_620)

    with pytest.raises(
        DocumentoNaoElegivel620,
        match="Conteudo apresentado diverge",
    ):
        with ambiente_620.begin() as conexao:
            aceitar(
                conexao,
                documento_id,
                conteudo_apresentado="Texto diferente",
            )

    assert contar(ambiente_620) == 0


def test_620_rascunho_e_arquivado_rejeitados(
    ambiente_620,
):
    rascunho_id = publicar(
        ambiente_620,
        estado="rascunho",
    )
    publicado_id = publicar(
        ambiente_620,
        texto="Politica de teste",
        tipo="politica_privacidade",
    )

    with ambiente_620.begin() as conexao:
        conexao.execute(
            update(documentos_616)
            .where(documentos_616.c.id == publicado_id)
            .values(estado="arquivado")
        )

    for documento_id in (rascunho_id, publicado_id):
        with pytest.raises(
            DocumentoNaoElegivel620,
            match="nao publicado",
        ):
            with ambiente_620.begin() as conexao:
                aceitar(conexao, documento_id)

    assert contar(ambiente_620) == 0


def test_620_tipo_e_versao_devem_coincidir(
    ambiente_620,
):
    documento_id = publicar(ambiente_620)

    for alteracoes in (
        {"tipo": "politica_privacidade"},
        {"versao": "v621"},
    ):
        with pytest.raises(
            DocumentoNaoElegivel620,
            match="Tipo ou versao divergente",
        ):
            with ambiente_620.begin() as conexao:
                aceitar(
                    conexao,
                    documento_id,
                    **alteracoes,
                )

    assert contar(ambiente_620) == 0


def test_620_rollback_nao_persiste_aceite(
    ambiente_620,
):
    documento_id = publicar(ambiente_620)

    with pytest.raises(RuntimeError):
        with ambiente_620.begin() as conexao:
            aceitar(conexao, documento_id)
            raise RuntimeError("Falha antes do commit")

    assert contar(ambiente_620) == 0

    with ambiente_620.begin() as conexao:
        aceitar(conexao, documento_id)

    assert contar(ambiente_620) == 1
