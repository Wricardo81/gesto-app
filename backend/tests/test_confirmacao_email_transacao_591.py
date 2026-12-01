
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services.conta_cliente_final_service import (
    criar_conta_cliente_final,
)
from services.confirmacao_email_cliente_service import (
    emitir_token_confirmacao_email,
)


def test_591_token_sem_commit_permite_rollback():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    ContaClienteFinal.__table__.create(bind=engine)
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            conta = criar_conta_cliente_final(
                db=db,
                nome="Cliente Token 591",
                email="token591@example.com",
                senha="SenhaSegura591!",
                telefone="81999998888",
            )

            assert conta.id is not None

            token = emitir_token_confirmacao_email(
                db=db,
                conta_id=conta.id,
                confirmar_transacao=False,
            )

            assert isinstance(token, str)
            assert len(token) > 20

            assert db.query(
                TokenConfirmacaoEmailCliente
            ).count() == 1

            db.rollback()

            assert db.query(
                TokenConfirmacaoEmailCliente
            ).count() == 0

        with Session(engine) as db:
            assert db.query(
                ContaClienteFinal
            ).count() == 1

            assert db.query(
                TokenConfirmacaoEmailCliente
            ).count() == 0

    finally:
        engine.dispose()
