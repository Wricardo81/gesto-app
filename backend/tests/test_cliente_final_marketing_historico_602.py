
import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import ContaClienteFinal
from services.conta_cliente_final_service import (
    criar_conta_cliente_final,
)
from cliente_final_consentimento_rascunho_585 import (
    ConsentimentoClienteFinalRascunho585 as Consentimento,
)
from cliente_final_marketing_historico_rascunho_602 import (
    consultar_autorizacao_marketing,
    registrar_decisao_marketing,
)


@pytest.fixture
def ambiente_602():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    @event.listens_for(engine, "connect")
    def ativar_chaves(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    ContaClienteFinal.__table__.create(bind=engine)
    Consentimento.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            ids = []
            for indice in (1, 2):
                conta = criar_conta_cliente_final(
                    db=db,
                    nome="Cliente Marketing",
                    email=f"marketing602_{indice}@example.com",
                    senha="SenhaSegura602!",
                    telefone="81999998888",
                )
                ids.append(conta.id)

        yield engine, ids
    finally:
        engine.dispose()


def registrar(db, conta_id, autorizado):
    return registrar_decisao_marketing(
        db=db,
        conta_cliente_id=conta_id,
        autorizado=autorizado,
        versao_texto="rascunho-602",
        origem="teste_local",
    )


def historico(db, conta_id):
    return (
        db.query(Consentimento)
        .filter_by(
            conta_cliente_id=conta_id,
            tipo="marketing_whatsapp",
        )
        .order_by(Consentimento.id)
        .all()
    )


def test_602_sem_historico_nao_autoriza(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is False


def test_602_recusa_inicial_registrada(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        registrar(db, ids[0], False)
        db.commit()

    with Session(engine) as db:
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is False
        assert len(historico(db, ids[0])) == 1


def test_602_revogacao_preserva_historico(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        primeiro = registrar(db, ids[0], True)
        id_primeiro = primeiro.id
        db.commit()

        registrar(db, ids[0], False)
        db.commit()

    with Session(engine) as db:
        registros = historico(db, ids[0])

        assert len(registros) == 2
        assert registros[0].id == id_primeiro
        assert [r.aceito for r in registros] == [True, False]
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is False


def test_602_nova_autorizacao_apos_revogacao(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        for valor in (True, False, True):
            registrar(db, ids[0], valor)
            db.commit()

    with Session(engine) as db:
        assert [r.aceito for r in historico(db, ids[0])] == [
            True, False, True,
        ]
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is True


def test_602_isolamento_entre_contas(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        registrar(db, ids[0], True)
        registrar(db, ids[1], False)
        db.commit()

    with Session(engine) as db:
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is True
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[1]
        ) is False
        assert len(historico(db, ids[0])) == 1
        assert len(historico(db, ids[1])) == 1


def test_602_valores_invalidos_e_rollback(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        for invalido in ("true", 1, None):
            with pytest.raises(ValueError):
                registrar(db, ids[0], invalido)

        registrar(db, ids[0], True)
        assert len(historico(db, ids[0])) == 1

        db.rollback()

    with Session(engine) as db:
        assert historico(db, ids[0]) == []
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is False
