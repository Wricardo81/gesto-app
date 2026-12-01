"""Testes do cadastro integrado com confirmacao de e-mail."""

from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services import cadastro_cliente_final_fluxo_service as fluxo
from services.confirmacao_email_cliente_service import (
    confirmar_email_cliente,
)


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


def cadastrar(db):
    return fluxo.cadastrar_cliente_e_solicitar_confirmacao(
        db=db,
        nome="Cliente Teste",
        email="  CLIENTE@EXAMPLE.COM ",
        senha="SenhaSegura2026!",
        telefone="81999999999",
        base_url_confirmacao=(
            "https://agenda.exemplo.com/confirmar-email"
        ),
    )


def test_cadastro_integrado_cria_conta_e_token(db, monkeypatch):
    envio = Mock(return_value={
        "transport": "fake",
        "accepted": True,
    })
    monkeypatch.setattr(
        fluxo, "enviar_email_confirmacao_cliente", envio
    )

    resultado = cadastrar(db)

    assert resultado["email"] == "cliente@example.com"
    assert resultado["email_confirmado"] is False
    assert resultado["confirmacao_solicitada"] is True

    conta = db.query(ContaClienteFinal).one()
    token = db.query(TokenConfirmacaoEmailCliente).one()

    assert conta.email_confirmado_em is None
    assert token.conta_cliente_id == conta.id
    envio.assert_called_once()


def test_resposta_nao_expoe_token_nem_senha(db, monkeypatch):
    monkeypatch.setattr(
        fluxo,
        "enviar_email_confirmacao_cliente",
        Mock(return_value={
            "transport": "fake",
            "accepted": True,
        }),
    )

    resultado = cadastrar(db)

    assert "SenhaSegura2026!" not in str(resultado)
    assert "token" not in resultado


def test_token_emitido_permite_confirmar_conta(db, monkeypatch):
    tokens = []

    def envio_simulado(**dados):
        tokens.append(dados["token"])
        return {
            "transport": "fake",
            "accepted": True,
        }

    monkeypatch.setattr(
        fluxo,
        "enviar_email_confirmacao_cliente",
        envio_simulado,
    )

    cadastrar(db)

    assert len(tokens) == 1
    assert confirmar_email_cliente(
        db=db,
        token=tokens[0],
    ) is True

    conta = db.query(ContaClienteFinal).one()
    assert conta.email_confirmado_em is not None


def test_falha_transporte_preserva_conta(db, monkeypatch):
    def falhar(**dados):
        raise fluxo.ErroTransporteEmail(
            "Falha simulada do provedor."
        )

    monkeypatch.setattr(
        fluxo,
        "enviar_email_confirmacao_cliente",
        falhar,
    )

    with pytest.raises(fluxo.ErroEnvioConfirmacaoCliente):
        cadastrar(db)

    contas = db.query(ContaClienteFinal).all()
    assert len(contas) == 1
    assert contas[0].email_confirmado_em is None


def test_provedor_nao_aceita_envio(db, monkeypatch):
    monkeypatch.setattr(
        fluxo,
        "enviar_email_confirmacao_cliente",
        Mock(return_value={
            "transport": "fake",
            "accepted": False,
        }),
    )

    with pytest.raises(fluxo.ErroEnvioConfirmacaoCliente):
        cadastrar(db)

    assert db.query(ContaClienteFinal).count() == 1


def test_cadastro_duplicado_nao_envia_outro_email(
    db, monkeypatch
):
    envio = Mock(return_value={
        "transport": "fake",
        "accepted": True,
    })

    monkeypatch.setattr(
        fluxo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    cadastrar(db)

    with pytest.raises(ValueError):
        cadastrar(db)

    assert db.query(ContaClienteFinal).count() == 1
    assert envio.call_count == 1
