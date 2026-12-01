"""Testes HTTP isolados do reenvio de confirmacao."""

from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import cliente_final_auth_router as modulo
from services import reenvio_confirmacao_cliente_service as servico


@pytest.fixture
def ambiente(monkeypatch):
    app = FastAPI()
    app.include_router(modulo.router)

    db_ficticio = object()

    def db_teste():
        yield db_ficticio

    app.dependency_overrides[
        modulo.get_db_cliente_final
    ] = db_teste

    app.dependency_overrides[
        modulo.obter_url_confirmacao_cliente
    ] = lambda: (
        "https://agenda.exemplo.com/confirmar-email"
    )

    solicitar = Mock(
        return_value=servico.RESPOSTA_GENERICA.copy()
    )

    monkeypatch.setattr(
        modulo,
        "solicitar_reenvio_confirmacao_cliente",
        solicitar,
    )

    with TestClient(app) as cliente:
        yield cliente, app, solicitar, db_ficticio


def test_reenvio_http_valido(ambiente):
    cliente, _, solicitar, db = ambiente

    resposta = cliente.post(
        "/api/cliente-final/reenviar-confirmacao",
        json={"email": "cliente@example.com"},
    )

    assert resposta.status_code == 202
    assert resposta.json() == servico.RESPOSTA_GENERICA

    solicitar.assert_called_once_with(
        db=db,
        email="cliente@example.com",
        base_url_confirmacao=(
            "https://agenda.exemplo.com/confirmar-email"
        ),
    )


def test_email_invalido_rejeitado(ambiente):
    cliente, _, solicitar, _ = ambiente

    resposta = cliente.post(
        "/api/cliente-final/reenviar-confirmacao",
        json={"email": "invalido"},
    )

    assert resposta.status_code == 422
    solicitar.assert_not_called()


def test_url_nao_configurada_retorna_503(ambiente):
    cliente, app, solicitar, _ = ambiente

    app.dependency_overrides[
        modulo.obter_url_confirmacao_cliente
    ] = lambda: None

    resposta = cliente.post(
        "/api/cliente-final/reenviar-confirmacao",
        json={"email": "cliente@example.com"},
    )

    assert resposta.status_code == 503
    solicitar.assert_not_called()


def test_resposta_nao_expoe_dados_sensiveis(ambiente):
    cliente, _, _, _ = ambiente

    resposta = cliente.post(
        "/api/cliente-final/reenviar-confirmacao",
        json={"email": "cliente@example.com"},
    )

    assert resposta.status_code == 202
    assert "cliente@example.com" not in resposta.text
    assert "token" not in resposta.text.lower()
    assert "senha" not in resposta.text.lower()
