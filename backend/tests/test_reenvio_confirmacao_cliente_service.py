"""Testes isolados do reenvio de confirmacao."""

from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services import reenvio_confirmacao_cliente_service as modulo
from services.confirmacao_email_cliente_service import (
    emitir_token_confirmacao_email,
    confirmar_email_cliente,
    agora_utc,
)


BASE_URL = "https://agenda.exemplo.com/confirmar-email"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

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
        telefone="81999999999",
        senha_hash="hash-ficticio",
        ativo=True,
        email_confirmado_em=None,
        criado_em=momento,
        atualizado_em=momento,
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)

    return registro


def reenviar(db, email="cliente@example.com"):
    return modulo.solicitar_reenvio_confirmacao_cliente(
        db=db,
        email=email,
        base_url_confirmacao=BASE_URL,
    )


def test_reenvio_para_conta_nao_confirmada(
    db, conta, monkeypatch
):
    envio = Mock(return_value={"accepted": True})

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    resposta = reenviar(db, " CLIENTE@EXAMPLE.COM ")

    assert resposta == modulo.RESPOSTA_GENERICA
    assert db.query(TokenConfirmacaoEmailCliente).count() == 1
    envio.assert_called_once()


def test_reenvio_invalida_token_anterior(
    db, conta, monkeypatch
):
    primeiro = emitir_token_confirmacao_email(
        db=db,
        conta_id=conta.id,
    )

    tokens_enviados = []

    def envio_simulado(**dados):
        tokens_enviados.append(dados["token"])
        return {"accepted": True}

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio_simulado,
    )

    # Simular 61 segundos sem esperar em tempo real.
    from datetime import timedelta

    momento_reenvio = modulo.agora_utc() + timedelta(
        seconds=61
    )

    monkeypatch.setattr(
        modulo,
        "agora_utc",
        lambda: momento_reenvio,
    )

    reenviar(db)

    assert len(tokens_enviados) == 1
    assert tokens_enviados[0] != primeiro

    assert confirmar_email_cliente(
        db=db, token=primeiro
    ) is False

    assert confirmar_email_cliente(
        db=db, token=tokens_enviados[0]
    ) is True


def test_email_inexistente_recebe_resposta_generica(
    db, monkeypatch
):
    envio = Mock()

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    resposta = reenviar(db, "inexistente@example.com")

    assert resposta == modulo.RESPOSTA_GENERICA
    envio.assert_not_called()


def test_conta_confirmada_nao_recebe_reenvio(
    db, conta, monkeypatch
):
    conta.email_confirmado_em = agora_utc()
    db.commit()

    envio = Mock()

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    assert reenviar(db) == modulo.RESPOSTA_GENERICA
    envio.assert_not_called()


def test_conta_inativa_nao_recebe_reenvio(
    db, conta, monkeypatch
):
    conta.ativo = False
    db.commit()

    envio = Mock()

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    assert reenviar(db) == modulo.RESPOSTA_GENERICA
    envio.assert_not_called()


def test_falha_transporte_nao_confirma_conta(
    db, conta, monkeypatch
):
    def falha_simulada(**dados):
        raise modulo.ErroTransporteEmail(
            "Falha simulada."
        )

    monkeypatch.setattr(
        modulo,
        "enviar_email_confirmacao_cliente",
        falha_simulada,
    )

    resposta = reenviar(db)

    db.refresh(conta)

    assert resposta == modulo.RESPOSTA_GENERICA
    assert conta.email_confirmado_em is None
    assert db.query(TokenConfirmacaoEmailCliente).count() == 1
