"""Testes HTTP de confirmacao da conta do cliente."""

from datetime import datetime, timezone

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
from services.confirmacao_email_cliente_service import (
    emitir_token_confirmacao_email,
)


@pytest.fixture
def ambiente():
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

    momento = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    with Session(engine) as db:
        conta = ContaClienteFinal(
            nome="Cliente Teste",
            email="cliente@example.com",
            senha_hash="hash-ficticio-de-teste",
            email_confirmado_em=None,
            ativo=True,
            criado_em=momento,
            atualizado_em=momento,
        )

        db.add(conta)
        db.commit()
        db.refresh(conta)

        conta_id = conta.id

        token = emitir_token_confirmacao_email(
            db=db,
            conta_id=conta_id,
        )

    try:
        with TestClient(app) as cliente:
            yield cliente, engine, conta_id, token
    finally:
        engine.dispose()


def test_confirmacao_valida(ambiente):
    cliente, engine, conta_id, token = ambiente

    resposta = cliente.post(
        "/api/cliente-final/confirmar-email",
        json={"token": token},
    )

    assert resposta.status_code == 200
    assert resposta.json()["email_confirmado"] is True

    with Session(engine) as db:
        conta = db.get(ContaClienteFinal, conta_id)
        assert conta.email_confirmado_em is not None


def test_token_nao_pode_ser_reutilizado(ambiente):
    cliente, _, _, token = ambiente

    primeira = cliente.post(
        "/api/cliente-final/confirmar-email",
        json={"token": token},
    )

    segunda = cliente.post(
        "/api/cliente-final/confirmar-email",
        json={"token": token},
    )

    assert primeira.status_code == 200
    assert segunda.status_code == 400


def test_token_invalido_rejeitado(ambiente):
    cliente, _, _, _ = ambiente

    resposta = cliente.post(
        "/api/cliente-final/confirmar-email",
        json={"token": "token-invalido"},
    )

    assert resposta.status_code == 400


def test_token_vazio_rejeitado(ambiente):
    cliente, _, _, _ = ambiente

    resposta = cliente.post(
        "/api/cliente-final/confirmar-email",
        json={"token": ""},
    )

    assert resposta.status_code == 400


def test_resposta_nao_expoe_token(ambiente):
    cliente, _, _, token = ambiente

    resposta = cliente.post(
        "/api/cliente-final/confirmar-email",
        json={"token": token},
    )

    assert resposta.status_code == 200
    assert token not in resposta.text
    assert "senha_hash" not in resposta.text
