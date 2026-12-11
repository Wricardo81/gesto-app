
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import ContaClienteFinal
from services.conta_cliente_final_service import (
    criar_conta_cliente_final,
)


def test_590_flush_sem_commit_permite_rollback():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    ContaClienteFinal.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            conta = criar_conta_cliente_final(
                db=db,
                nome="Cliente Transacao 590",
                email="transacao590@example.com",
                senha="SenhaTransacao590!",
                telefone="81999998888",
                confirmar_transacao=False,
            )

            assert conta.id is not None
            assert db.query(ContaClienteFinal).count() == 1

            db.rollback()

            assert db.query(ContaClienteFinal).count() == 0

        with Session(engine) as db:
            assert db.query(ContaClienteFinal).count() == 0

    finally:
        engine.dispose()
