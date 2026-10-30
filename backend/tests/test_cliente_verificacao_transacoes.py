"""
Testes transacionais dos desafios OTP do BitsAgenda OS.

SQLite em memoria; nenhum banco operacional utilizado.
"""

from datetime import datetime, timedelta, UTC

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import DesafioVerificacaoCliente
from services import cliente_verificacao_service as servico


@pytest.fixture()
def ambiente_otp_transacional():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    DesafioVerificacaoCliente.__table__.create(bind=engine)

    agora = datetime.now(UTC).replace(tzinfo=None)

    with Session(engine) as db:
        db.add(
            DesafioVerificacaoCliente(
                barbearia_slug="tenant-a",
                telefone_cliente="81999990001",
                desafio_id="desafio-transacional-001",
                codigo_hash="a" * 64,
                criado_em=agora,
                expira_em=agora + timedelta(minutes=5),
                tentativas=0,
            )
        )
        db.commit()

    try:
        yield engine, agora
    finally:
        engine.dispose()


def test_desafio_pode_ser_consumido_uma_vez(
    ambiente_otp_transacional,
):
    engine, agora = ambiente_otp_transacional

    with Session(engine) as db:
        primeiro = servico.consumir_desafio_otp(
            db=db,
            tenant_slug="tenant-a",
            desafio_id="desafio-transacional-001",
            agora=agora,
        )
        db.commit()

    assert primeiro is True

    with Session(engine) as db:
        segundo = servico.consumir_desafio_otp(
            db=db,
            tenant_slug="tenant-a",
            desafio_id="desafio-transacional-001",
            agora=agora,
        )
        db.commit()

    assert segundo is False


def test_tentativa_incorreta_incrementa_contador(
    ambiente_otp_transacional,
):
    engine, agora = ambiente_otp_transacional

    with Session(engine) as db:
        assert servico.registrar_tentativa_otp(
            db=db,
            tenant_slug="tenant-a",
            desafio_id="desafio-transacional-001",
            agora=agora,
        ) is True
        db.commit()

        registro = db.query(
            DesafioVerificacaoCliente
        ).filter_by(
            desafio_id="desafio-transacional-001"
        ).one()

        assert registro.tentativas == 1


def test_quinta_tentativa_bloqueia_desafio(
    ambiente_otp_transacional,
):
    engine, agora = ambiente_otp_transacional

    with Session(engine) as db:
        for _ in range(5):
            assert servico.registrar_tentativa_otp(
                db=db,
                tenant_slug="tenant-a",
                desafio_id="desafio-transacional-001",
                agora=agora,
            ) is True

        db.commit()

        registro = db.query(
            DesafioVerificacaoCliente
        ).filter_by(
            desafio_id="desafio-transacional-001"
        ).one()

        assert registro.tentativas == 5
        assert registro.bloqueado_em is not None

        assert servico.consumir_desafio_otp(
            db=db,
            tenant_slug="tenant-a",
            desafio_id="desafio-transacional-001",
            agora=agora,
        ) is False


def test_desafio_expirado_nao_pode_ser_consumido(
    ambiente_otp_transacional,
):
    engine, agora = ambiente_otp_transacional

    with Session(engine) as db:
        resultado = servico.consumir_desafio_otp(
            db=db,
            tenant_slug="tenant-a",
            desafio_id="desafio-transacional-001",
            agora=agora + timedelta(minutes=6),
        )
        db.commit()

    assert resultado is False


def test_tenant_diferente_nao_consume_desafio(
    ambiente_otp_transacional,
):
    engine, agora = ambiente_otp_transacional

    with Session(engine) as db:
        resultado = servico.consumir_desafio_otp(
            db=db,
            tenant_slug="tenant-b",
            desafio_id="desafio-transacional-001",
            agora=agora,
        )
        db.commit()

        registro = db.query(
            DesafioVerificacaoCliente
        ).filter_by(
            desafio_id="desafio-transacional-001"
        ).one()

        assert registro.usado_em is None

    assert resultado is False


def test_sexta_tentativa_e_rejeitada(
    ambiente_otp_transacional,
):
    engine, agora = ambiente_otp_transacional

    with Session(engine) as db:
        for _ in range(5):
            servico.registrar_tentativa_otp(
                db=db,
                tenant_slug="tenant-a",
                desafio_id="desafio-transacional-001",
                agora=agora,
            )

        sexta = servico.registrar_tentativa_otp(
            db=db,
            tenant_slug="tenant-a",
            desafio_id="desafio-transacional-001",
            agora=agora,
        )

        db.commit()

        assert sexta is False
