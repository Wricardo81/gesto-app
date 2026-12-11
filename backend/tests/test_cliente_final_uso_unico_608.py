
from dataclasses import replace

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from test_cliente_final_marketing_historico_602 import (
    ambiente_602,
    historico,
)

from cliente_final_marketing_catalogo_rascunho_606 import (
    preparar_texto_marketing,
)

from cliente_final_apresentacao_marketing_rascunho_607 import (
    apresentar_texto,
)

from cliente_final_uso_unico_rascunho_608 import (
    ComprovanteJaUtilizado608,
    registrar_autorizacao_uso_unico,
    usos_608,
)


SEGREDO = b"segredo-experimental-608-com-mais-de-32-bytes"
AGORA = 1790000000


def documento():
    return replace(
        preparar_texto_marketing(
            versao="marketing-teste-608",
            conteudo="Mensagem promocional ficticia.",
        ),
        estado="publicado",
    )


def emitir(conta_id):
    return apresentar_texto(
        documento=documento(),
        conta_cliente_id=conta_id,
        segredo=SEGREDO,
        agora=AGORA,
    )["comprovante"]


def registrar(db, conta_id, comprovante):
    return registrar_autorizacao_uso_unico(
        db=db,
        conta_cliente_id=conta_id,
        autorizado=True,
        comprovante=comprovante,
        documento=documento(),
        segredo=SEGREDO,
        agora=AGORA,
    )


@pytest.fixture
def ambiente_608(ambiente_602):
    engine, ids = ambiente_602

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    usos_608.create(bind=engine)

    yield engine, ids


def total_usos(db):
    return len(db.execute(select(usos_608)).all())


def test_608_primeiro_uso_valido(ambiente_608):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    with Session(engine) as db:
        with db.begin():
            registro = registrar(db, ids[0], comprovante)
            assert registro.id is not None

    with Session(engine) as db:
        assert total_usos(db) == 1
        assert len(historico(db, ids[0])) == 1


def test_608_reutilizacao_bloqueada(ambiente_608):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    with Session(engine) as db:
        with db.begin():
            registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        with pytest.raises(ComprovanteJaUtilizado608):
            with db.begin():
                registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        assert total_usos(db) == 1
        assert len(historico(db, ids[0])) == 1


def test_608_rollback_libera_comprovante(ambiente_608):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    with Session(engine) as db:
        with db.begin():
            registrar(db, ids[0], comprovante)

            assert total_usos(db) == 1
            assert len(historico(db, ids[0])) == 1

            db.rollback()

    with Session(engine) as db:
        assert total_usos(db) == 0
        assert historico(db, ids[0]) == []

    with Session(engine) as db:
        with db.begin():
            registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        assert total_usos(db) == 1
        assert len(historico(db, ids[0])) == 1


def test_608_comprovante_alterado_nao_consumido(ambiente_608):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    payload, assinatura = comprovante.split(".")

    alterado = payload + "." + (
        ("A" if assinatura[0] != "A" else "B")
        + assinatura[1:]
    )

    with Session(engine) as db:
        with pytest.raises(ValueError):
            with db.begin():
                registrar(db, ids[0], alterado)

    with Session(engine) as db:
        assert total_usos(db) == 0
        assert historico(db, ids[0]) == []


def test_608_novo_comprovante_mesma_conta(ambiente_608):
    engine, ids = ambiente_608
    primeiro = emitir(ids[0])
    segundo = emitir(ids[0])

    assert primeiro != segundo

    with Session(engine) as db:
        with db.begin():
            registrar(db, ids[0], primeiro)
            registrar(db, ids[0], segundo)

    with Session(engine) as db:
        assert total_usos(db) == 2
        assert len(historico(db, ids[0])) == 2
