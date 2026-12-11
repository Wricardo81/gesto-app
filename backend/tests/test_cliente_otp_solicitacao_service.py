
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import DesafioVerificacaoCliente
from services.cliente_otp_solicitacao_service import (
    avaliar_limite_solicitacao_otp,
)


TENANT = "tenant-otp-limites"
TELEFONE = "5581999990001"


@pytest.fixture()
def ambiente():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    DesafioVerificacaoCliente.__table__.create(bind=engine)

    agora = datetime.now(UTC).replace(tzinfo=None)

    with Session(engine) as db:
        yield db, agora

    engine.dispose()


def registrar(db, agora, minutos_atras, indice):
    db.add(
        DesafioVerificacaoCliente(
            barbearia_slug=TENANT,
            telefone_cliente=TELEFONE,
            desafio_id=f"limite-{indice}",
            codigo_hash="a" * 64,
            criado_em=agora - timedelta(minutes=minutos_atras),
            expira_em=agora + timedelta(minutes=5),
            tentativas=0,
        )
    )
    db.flush()


def avaliar(db, agora, tenant=TENANT, telefone=TELEFONE):
    return avaliar_limite_solicitacao_otp(
        db=db,
        tenant_slug=tenant,
        telefone=telefone,
        agora=agora,
    )


def test_primeira_solicitacao_permitida(ambiente):
    db, agora = ambiente

    assert avaliar(db, agora) == (True, 0)


def test_nova_solicitacao_antes_de_60_segundos_bloqueada(ambiente):
    db, agora = ambiente

    registrar(db, agora, 0, 1)

    permitido, espera = avaliar(db, agora)

    assert permitido is False
    assert espera == 60


def test_apos_intervalo_minimo_permite_nova_solicitacao(ambiente):
    db, agora = ambiente

    registrar(db, agora, 2, 1)

    assert avaliar(db, agora) == (True, 0)


def test_tres_solicitacoes_na_hora_bloqueiam(ambiente):
    db, agora = ambiente

    registrar(db, agora, 50, 1)
    registrar(db, agora, 30, 2)
    registrar(db, agora, 10, 3)

    permitido, espera = avaliar(db, agora)

    assert permitido is False
    assert espera > 0


def test_outro_tenant_tem_contagem_independente(ambiente):
    db, agora = ambiente

    registrar(db, agora, 0, 1)

    assert avaliar(
        db, agora, tenant="tenant-diferente"
    ) == (True, 0)


def test_outro_telefone_tem_contagem_independente(ambiente):
    db, agora = ambiente

    registrar(db, agora, 0, 1)

    assert avaliar(
        db, agora, telefone="5581999990002"
    ) == (True, 0)


def test_registro_antigo_nao_bloqueia(ambiente):
    db, agora = ambiente

    registrar(db, agora, 65, 1)

    assert avaliar(db, agora) == (True, 0)
