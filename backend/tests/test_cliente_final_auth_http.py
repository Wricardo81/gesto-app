"""Testes HTTP do login do cliente final."""

from datetime import datetime, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import ContaClienteFinal, LimiteLoginClienteFinal
from security import gerar_hash_senha
from routers import cliente_final_auth_router as modulo


@pytest.fixture
def ambiente():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    ContaClienteFinal.__table__.create(bind=engine)
    LimiteLoginClienteFinal.__table__.create(bind=engine)

    def db_teste():
        with Session(engine) as db:
            yield db

    app = FastAPI()
    app.include_router(modulo.router)

    app.dependency_overrides[
        modulo.get_db_cliente_final
    ] = db_teste

    momento = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    with Session(engine) as db:
        conta = ContaClienteFinal(
            nome="Cliente Teste",
            email="cliente@example.com",
            telefone="81999999999",
            senha_hash=gerar_hash_senha("SenhaSegura2026!"),
            email_confirmado_em=momento,
            ativo=True,
            criado_em=momento,
            atualizado_em=momento,
        )

        db.add(conta)
        db.commit()

    try:
        with TestClient(app) as cliente:
            yield cliente
    finally:
        engine.dispose()


def test_login_http_valido(ambiente):
    resposta = ambiente.post(
        "/api/cliente-final/login",
        json={
            "email": "cliente@example.com",
            "senha": "SenhaSegura2026!",
        },
    )

    assert resposta.status_code == 200
    assert resposta.json()["token_type"] == "bearer"
    assert resposta.json()["access_token"]


def test_login_http_invalido(ambiente):
    resposta = ambiente.post(
        "/api/cliente-final/login",
        json={
            "email": "cliente@example.com",
            "senha": "SenhaIncorreta2026!",
        },
    )

    assert resposta.status_code == 401


def test_me_exige_sessao(ambiente):
    resposta = ambiente.get(
        "/api/cliente-final/me"
    )

    assert resposta.status_code == 401


def test_me_retorna_somente_propria_conta(ambiente):
    login = ambiente.post(
        "/api/cliente-final/login",
        json={
            "email": "cliente@example.com",
            "senha": "SenhaSegura2026!",
        },
    )

    assert login.status_code == 200

    token = login.json()["access_token"]

    resposta = ambiente.get(
        "/api/cliente-final/me",
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert resposta.status_code == 200
    assert resposta.json()["email"] == "cliente@example.com"
    assert "senha_hash" not in resposta.json()


def test_cinco_falhas_e_sexta_bloqueada(ambiente):
    for _ in range(5):
        resposta = ambiente.post(
            "/api/cliente-final/login",
            json={
                "email": "cliente@example.com",
                "senha": "SenhaIncorreta2026!",
            },
        )
        assert resposta.status_code == 401

    resposta = ambiente.post(
        "/api/cliente-final/login",
        json={
            "email": "cliente@example.com",
            "senha": "SenhaSegura2026!",
        },
    )

    assert resposta.status_code == 429


def test_login_valido_limpa_contador(ambiente):
    for _ in range(3):
        resposta = ambiente.post(
            "/api/cliente-final/login",
            json={
                "email": "cliente@example.com",
                "senha": "SenhaIncorreta2026!",
            },
        )
        assert resposta.status_code == 401

    sucesso = ambiente.post(
        "/api/cliente-final/login",
        json={
            "email": "cliente@example.com",
            "senha": "SenhaSegura2026!",
        },
    )

    assert sucesso.status_code == 200

    for _ in range(5):
        resposta = ambiente.post(
            "/api/cliente-final/login",
            json={
                "email": "cliente@example.com",
                "senha": "SenhaIncorreta2026!",
            },
        )
        assert resposta.status_code == 401


def test_contas_possuem_contadores_independentes(ambiente):
    for _ in range(6):
        ambiente.post(
            "/api/cliente-final/login",
            json={
                "email": "cliente@example.com",
                "senha": "SenhaIncorreta2026!",
            },
        )

    resposta = ambiente.post(
        "/api/cliente-final/login",
        json={
            "email": "outra@example.com",
            "senha": "SenhaIncorreta2026!",
        },
    )

    assert resposta.status_code == 401
