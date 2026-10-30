
"""Testes de atomicidade transacional do fluxo OTP.

Somente SQLite em memoria. Nenhum banco operacional.
"""

from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    DesafioVerificacaoCliente,
    SessaoVerificadaCliente,
)
from services import cliente_verificacao_service as servico


TENANT = "tenant-rollback"
TELEFONE = "5581999990001"
DESAFIO = "desafio-rollback-001"
CODIGO = "123456"
CHAVE = "segredo-exclusivo-de-teste-rollback"


@pytest.fixture()
def ambiente():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    DesafioVerificacaoCliente.__table__.create(bind=engine)
    SessaoVerificadaCliente.__table__.create(bind=engine)

    agora = datetime.now(UTC).replace(tzinfo=None)

    with Session(engine) as db:
        db.add(
            DesafioVerificacaoCliente(
                barbearia_slug=TENANT,
                telefone_cliente=TELEFONE,
                desafio_id=DESAFIO,
                codigo_hash=servico.calcular_hash_otp(
                    codigo=CODIGO,
                    tenant_slug=TENANT,
                    telefone=TELEFONE,
                    desafio_id=DESAFIO,
                    chave_secreta=CHAVE,
                ),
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


def verificar(db, agora, codigo=CODIGO):
    return servico.verificar_otp_e_criar_sessao_cliente(
        db=db,
        tenant_slug=TENANT,
        telefone=TELEFONE,
        desafio_id=DESAFIO,
        codigo=codigo,
        chave_secreta=CHAVE,
        agora=agora,
    )


def test_rollback_desfaz_consumo_e_sessao(ambiente):
    engine, agora = ambiente

    with Session(engine) as db:
        token = verificar(db, agora)
        db.flush()

        assert isinstance(token, str)
        assert db.query(SessaoVerificadaCliente).count() == 1

        db.rollback()

    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()

        assert desafio.usado_em is None
        assert desafio.tentativas == 0
        assert db.query(SessaoVerificadaCliente).count() == 0


def test_falha_ao_criar_sessao_permite_rollback(ambiente):
    engine, agora = ambiente

    with Session(engine) as db:
        with patch.object(
            servico,
            "criar_sessao_verificada_cliente",
            side_effect=RuntimeError("falha simulada"),
        ):
            with pytest.raises(RuntimeError):
                verificar(db, agora)

        db.rollback()

    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()

        assert desafio.usado_em is None
        assert db.query(SessaoVerificadaCliente).count() == 0


def test_tentativa_incorreta_exige_commit(ambiente):
    engine, agora = ambiente

    with Session(engine) as db:
        assert verificar(db, agora, codigo="999999") is None

        db.flush()

        desafio = db.query(DesafioVerificacaoCliente).one()
        assert desafio.tentativas == 1

        db.rollback()

    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()

        assert desafio.tentativas == 0

        assert verificar(
            db, agora, codigo="999999"
        ) is None

        db.commit()

    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()

        assert desafio.tentativas == 1
