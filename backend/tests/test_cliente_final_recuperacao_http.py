"""Testes HTTP isolados da recuperacao de senha."""

from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import cliente_final_auth_router as modulo
from services.solicitacao_recuperacao_cliente_final_service import (
    RESPOSTA_GENERICA,
)


URL = "https://agenda.exemplo.com/recuperar-senha.html"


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
        modulo.obter_url_recuperacao_cliente
    ] = lambda: URL

    solicitar = Mock(
        return_value=RESPOSTA_GENERICA.copy()
    )
    redefinir = Mock(return_value=True)

    monkeypatch.setattr(
        modulo,
        "solicitar_recuperacao_senha_cliente",
        solicitar,
    )
    monkeypatch.setattr(
        modulo,
        "redefinir_senha_cliente",
        redefinir,
    )

    with TestClient(app) as cliente:
        yield cliente, app, solicitar, redefinir, db_ficticio


def test_solicitacao_retorna_202(ambiente):
    cliente, _, solicitar, _, db = ambiente

    resposta = cliente.post(
        "/api/cliente-final/solicitar-recuperacao",
        json={"email": "cliente@example.com"},
    )

    assert resposta.status_code == 202
    assert resposta.json() == RESPOSTA_GENERICA

    solicitar.assert_called_once_with(
        db=db,
        email="cliente@example.com",
        base_url_recuperacao=URL,
    )


def test_email_desconhecido_tem_resposta_generica(ambiente):
    cliente, _, solicitar, _, _ = ambiente

    resposta = cliente.post(
        "/api/cliente-final/solicitar-recuperacao",
        json={"email": "desconhecido@example.com"},
    )

    assert resposta.status_code == 202
    assert resposta.json() == RESPOSTA_GENERICA
    assert "desconhecido@example.com" not in resposta.text
    solicitar.assert_called_once()


def test_email_invalido_rejeitado(ambiente):
    cliente, _, solicitar, _, _ = ambiente

    resposta = cliente.post(
        "/api/cliente-final/solicitar-recuperacao",
        json={"email": "email-invalido"},
    )

    assert resposta.status_code == 422
    solicitar.assert_not_called()


def test_solicitacao_sem_url_retorna_503(ambiente):
    cliente, app, solicitar, _, _ = ambiente

    app.dependency_overrides[
        modulo.obter_url_recuperacao_cliente
    ] = lambda: None

    resposta = cliente.post(
        "/api/cliente-final/solicitar-recuperacao",
        json={"email": "cliente@example.com"},
    )

    assert resposta.status_code == 503
    solicitar.assert_not_called()


def test_redefinicao_valida_retorna_200(ambiente):
    cliente, _, _, redefinir, db = ambiente

    resposta = cliente.post(
        "/api/cliente-final/redefinir-senha",
        json={
            "token": "token-simulado",
            "nova_senha": "NovaSenhaSegura2026!",
        },
    )

    assert resposta.status_code == 200
    assert resposta.json()["senha_redefinida"] is True

    redefinir.assert_called_once_with(
        db=db,
        token="token-simulado",
        nova_senha="NovaSenhaSegura2026!",
    )


def test_token_invalido_retorna_400(ambiente):
    cliente, _, _, redefinir, _ = ambiente
    redefinir.return_value = False

    resposta = cliente.post(
        "/api/cliente-final/redefinir-senha",
        json={
            "token": "token-invalido",
            "nova_senha": "NovaSenhaSegura2026!",
        },
    )

    assert resposta.status_code == 400


def test_senha_curta_rejeitada(ambiente):
    cliente, _, _, redefinir, _ = ambiente

    resposta = cliente.post(
        "/api/cliente-final/redefinir-senha",
        json={
            "token": "token-simulado",
            "nova_senha": "curta",
        },
    )

    assert resposta.status_code == 422
    redefinir.assert_not_called()


def test_redefinicao_nao_expoe_dados_sensiveis(ambiente):
    cliente, _, _, _, _ = ambiente

    token = "segredo-temporario-simulado"

    resposta = cliente.post(
        "/api/cliente-final/redefinir-senha",
        json={
            "token": token,
            "nova_senha": "NovaSenhaSegura2026!",
        },
    )

    assert resposta.status_code == 200
    assert token not in resposta.text
    assert "NovaSenhaSegura2026!" not in resposta.text
    assert "senha_hash" not in resposta.text
