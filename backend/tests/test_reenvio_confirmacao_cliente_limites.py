"""Testes dos limites persistidos de reenvio."""

from datetime import timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services import reenvio_confirmacao_cliente_service as modulo
from services.confirmacao_email_cliente_service import agora_utc


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    ContaClienteFinal.__table__.create(bind=engine)
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


@pytest.fixture
def conta(db):
    momento = agora_utc()

    registro = ContaClienteFinal(
        nome="Cliente Teste",
        email="cliente@example.com",
        senha_hash="hash-de-teste",
        ativo=True,
        criado_em=momento,
        atualizado_em=momento,
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)

    return registro


def registrar_token(db, conta_id, criado_em, indice):
    db.add(
        TokenConfirmacaoEmailCliente(
            conta_cliente_id=conta_id,
            token_hash=f"{indice:064x}",
            criado_em=criado_em,
            expira_em=criado_em + timedelta(minutes=30),
            utilizado_em=None,
        )
    )
    db.commit()


def solicitar(db):
    return modulo.solicitar_reenvio_confirmacao_cliente(
        db=db,
        email="cliente@example.com",
        base_url_confirmacao=(
            "https://agenda.exemplo.com/confirmar"
        ),
    )


def test_intervalo_minimo_60_segundos(
    db, conta, monkeypatch
):
    registrar_token(
        db,
        conta.id,
        agora_utc() - timedelta(seconds=15),
        1,
    )

    envio = Mock(return_value={"accepted": True})

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    assert solicitar(db) == modulo.RESPOSTA_GENERICA
    envio.assert_not_called()

    assert db.query(TokenConfirmacaoEmailCliente).count() == 1


def test_limite_cinco_emissoes_por_hora(
    db, conta, monkeypatch
):
    momento = agora_utc()

    for indice in range(5):
        registrar_token(
            db,
            conta.id,
            momento - timedelta(minutes=5 + indice * 5),
            indice + 1,
        )

    envio = Mock(return_value={"accepted": True})

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    assert solicitar(db) == modulo.RESPOSTA_GENERICA
    envio.assert_not_called()


def test_reenvio_permitido_apos_intervalo(
    db, conta, monkeypatch
):
    registrar_token(
        db,
        conta.id,
        agora_utc() - timedelta(minutes=2),
        1,
    )

    envio = Mock(return_value={"accepted": True})

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    assert solicitar(db) == modulo.RESPOSTA_GENERICA
    envio.assert_called_once()

    assert db.query(TokenConfirmacaoEmailCliente).count() == 2
