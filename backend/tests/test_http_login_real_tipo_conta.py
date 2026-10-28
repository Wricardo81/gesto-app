import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database
import models
import security
from database import Base
from routers import auth_router

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

Session = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)

database.SessaoLocal = Session

def get_db_teste():
    db = Session()
    try:
        yield db
    finally:
        db.close()

app = FastAPI()

app.dependency_overrides[
    auth_router.get_db
] = get_db_teste

app.include_router(auth_router.router)

# Somente no processo isolado:
# nao testar hashing aqui, mas a emissao real do JWT.
def verificar_senha_teste(senha, hash_armazenado):
    return (
        senha == "senha-exclusiva-de-teste"
        and hash_armazenado == "hash-somente-teste"
    )

auth_router.verificar_senha = verificar_senha_teste

with Session() as db:
    administrador = models.Barbearia(
        slug="tenant-login-teste",
        nome="Empresa Teste",
        email="admin-login@teste.com",
        senha_hash="hash-somente-teste",
    )

    operacional = models.UsuarioOperacional(
        barbearia_slug="tenant-login-teste",
        nome="Prestador Teste",
        email="operacional-login@teste.com",
        senha_hash="hash-somente-teste",
        papel="prestador",
        permissoes_json='["ver_agenda_propria"]',
        profissional_nome="Profissional Teste",
        ativo=True,
    )

    db.add_all([administrador, operacional])
    db.commit()
    db.refresh(operacional)

    operacional_id = operacional.id

cenario = os.environ["CENARIO_LOGIN"]

email = (
    "admin-login@teste.com"
    if cenario == "administrador"
    else "operacional-login@teste.com"
)

with TestClient(app) as client:
    resposta = client.post(
        "/api/auth/login",
        json={
            "email": email,
            "senha": "senha-exclusiva-de-teste",
        },
    )

    assert resposta.status_code == 200, (
        f"Login real falhou: HTTP {resposta.status_code}"
    )

    dados = resposta.json()
    assert dados["token_type"] == "bearer"

    token = dados["access_token"]
    payload = security.decodificar_token(token)

    assert payload["sub"] == "tenant-login-teste"
    assert payload["tenant_slug"] == "tenant-login-teste"

    if cenario == "administrador":
        assert payload["tipo_conta"] == "tenant_admin"
        assert payload["papel"] == "gestor"
        assert payload["permissoes"] == ["*"]
        assert "usuario_operacional_id" not in payload
    else:
        assert payload["tipo_conta"] == "usuario_operacional"
        assert payload["usuario_operacional_id"] == operacional_id
        assert payload["papel"] == "prestador"
        assert payload["permissoes"] == ["ver_agenda_propria"]

    # Confirma que o token emitido pela rota real
    # funciona na dependencia efetiva de autenticacao.
    contexto = security.validar_tipo_conta_jwt(payload)
    contexto = security.validar_usuario_operacional_atual(
        contexto
    )
    contexto = security.montar_contexto_usuario(contexto)

    assert contexto["tenant_slug"] == "tenant-login-teste"

    if cenario == "administrador":
        assert contexto["papel"] == "gestor"
    else:
        assert contexto["papel"] == "prestador"

print("OK: login HTTP e JWT tipado validado.")
"""


@pytest.mark.parametrize(
    "cenario",
    [
        "administrador",
        "operacional",
    ],
)
def test_login_real_emite_tipo_conta_correto(cenario):
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "CENARIO_LOGIN": cenario,
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-login-http-tipado-"
            "nao-utilizar-em-producao"
        ),
        "WHATSAPP_TRANSPORT_MODE": "fake",
        "EMAIL_TRANSPORT_MODE": "fake",
    })

    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    resultado = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )
