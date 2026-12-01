"""Testes HTTP de consulta individual com FastAPI TestClient."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import agendamento_router as router
from services.acesso_individual_cliente_service import (
    gerar_credencial_acesso_individual,
)


TENANT = "empresa-teste"
CODIGO = "reserva-http-123"

CHAVE = "chave-http-de-teste-com-mais-de-trinta-e-dois-caracteres"


@pytest.fixture
def ambiente(monkeypatch):
    app = FastAPI()
    app.include_router(router.router)

    agendamento = SimpleNamespace(
        codigo_publico=CODIGO,
        barbearia_slug=TENANT,
    )

    consulta = Mock()
    consulta.filter.return_value.first.return_value = agendamento

    db = Mock()
    db.query.return_value = consulta

    app.dependency_overrides[router.get_db] = lambda: db

    configuracao = {
        "chave": CHAVE,
    }

    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: SimpleNamespace(
            cliente_acesso_individual_secret_key=(
                configuracao["chave"]
            )
        ),
    )

    monkeypatch.setattr(
        router,
        "obter_configuracao_cancelamento",
        lambda *args, **kwargs: 24,
    )

    monkeypatch.setattr(
        router,
        "serializar_agendamento_publico",
        lambda item: {
            "codigo_publico": item.codigo_publico,
        },
    )

    monkeypatch.setattr(
        router,
        "calcular_permissao_cancelamento_cliente",
        lambda *args: {"pode_cancelar": True},
    )

    monkeypatch.setattr(
        router,
        "calcular_permissao_reagendamento_cliente",
        lambda *args: {"pode_reagendar": True},
    )

    with TestClient(app) as client:
        yield client, configuracao

    app.dependency_overrides.clear()


def gerar_token():
    return gerar_credencial_acesso_individual(
        tenant_slug=TENANT,
        codigo_publico=CODIGO,
        chave_secreta=CHAVE,
    )


def consultar(client, token=None):
    headers = {}

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    return client.get(
        f"/api/{TENANT}/agendamentos/publico/{CODIGO}",
        headers=headers,
    )


def test_http_credencial_valida(ambiente):
    client, _ = ambiente

    resposta = consultar(client, gerar_token())

    assert resposta.status_code == 200
    assert (
        resposta.json()["agendamento"]["codigo_publico"]
        == CODIGO
    )


def test_http_credencial_ausente(ambiente):
    client, _ = ambiente

    resposta = consultar(client)

    assert resposta.status_code == 403


def test_http_credencial_invalida(ambiente):
    client, _ = ambiente

    resposta = consultar(client, "token-inventado")

    assert resposta.status_code == 403


def test_http_chave_ausente(ambiente):
    client, configuracao = ambiente

    configuracao["chave"] = ""

    resposta = consultar(client, gerar_token())

    assert resposta.status_code == 503
