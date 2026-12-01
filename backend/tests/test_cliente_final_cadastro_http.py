"""Testes HTTP do cadastro de clientes finais."""

from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from routers import cliente_final_auth_router as modulo
from services import cadastro_cliente_final_fluxo_service as fluxo


@pytest.fixture
def ambiente(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    ContaClienteFinal.__table__.create(bind=engine)
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)

    def db_teste():
        with Session(engine) as db:
            yield db

    app = FastAPI()
    app.include_router(modulo.router)

    app.dependency_overrides[
        modulo.get_db_cliente_final
    ] = db_teste

    app.dependency_overrides[
        modulo.obter_url_confirmacao_cliente
    ] = lambda: "https://agenda.exemplo.com/confirmar-email"

    envio = Mock(return_value={
        "transport": "fake",
        "accepted": True,
    })

    monkeypatch.setattr(
        fluxo,
        "enviar_email_confirmacao_cliente",
        envio,
    )

    try:
        with TestClient(app) as cliente:
            yield cliente, engine, envio
    finally:
        engine.dispose()


def dados_cadastro(**alteracoes):
    dados = {
        "nome": "Cliente Teste",
        "email": "cliente@example.com",
        "senha": "SenhaSegura2026!",
        "telefone": "81999999999",
    }
    dados.update(alteracoes)
    return dados


def test_cadastro_cria_conta_nao_confirmada(ambiente):
    cliente, engine, envio = ambiente

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados_cadastro(),
    )

    assert resposta.status_code == 202
    assert "senha" not in resposta.json()
    assert "token" not in resposta.json()

    with Session(engine) as db:
        conta = db.query(ContaClienteFinal).one()

        assert conta.email_confirmado_em is None
        assert conta.senha_hash != "SenhaSegura2026!"
        assert db.query(TokenConfirmacaoEmailCliente).count() == 1

    envio.assert_called_once()


def test_duplicidade_retorna_resposta_generica(ambiente):
    cliente, engine, envio = ambiente

    primeira = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados_cadastro(),
    )

    segunda = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados_cadastro(),
    )

    assert primeira.status_code == 202
    assert segunda.status_code == 202
    assert primeira.json() == segunda.json()

    with Session(engine) as db:
        assert db.query(ContaClienteFinal).count() == 1

    assert envio.call_count == 1


def test_senha_curta_rejeitada(ambiente):
    cliente, engine, envio = ambiente

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados_cadastro(senha="curta"),
    )

    assert resposta.status_code == 422

    with Session(engine) as db:
        assert db.query(ContaClienteFinal).count() == 0

    envio.assert_not_called()


def test_falha_email_preserva_conta(ambiente):
    cliente, engine, envio = ambiente

    envio.side_effect = fluxo.ErroTransporteEmail(
        "Falha simulada."
    )

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados_cadastro(),
    )

    assert resposta.status_code == 202

    with Session(engine) as db:
        conta = db.query(ContaClienteFinal).one()
        assert conta.email_confirmado_em is None


def test_sem_url_configurada_retorna_503(ambiente):
    cliente, engine, envio = ambiente

    app = cliente.app
    app.dependency_overrides[
        modulo.obter_url_confirmacao_cliente
    ] = lambda: None

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados_cadastro(),
    )

    assert resposta.status_code == 503

    with Session(engine) as db:
        assert db.query(ContaClienteFinal).count() == 0

    envio.assert_not_called()
