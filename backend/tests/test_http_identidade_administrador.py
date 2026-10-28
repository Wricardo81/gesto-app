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

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import database
import models
import security
from database import Base

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

Session = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)
database.SessaoLocal = Session

app = FastAPI()

@app.get("/api/auth/me")
def me(
    contexto=Depends(security.obter_contexto_usuario_logado),
):
    return {
        "papel": contexto["papel"],
        "tenant_slug": contexto["tenant_slug"],
    }

if os.environ["CENARIO_IDENTIDADE"] == "existente":
    with Session() as db:
        admin = models.Barbearia(
            slug="tenant-admin-teste",
            email="admin-identidade@teste.com",
            nome="Estabelecimento Teste",
            senha_hash="hash-ficticio",
        )
        db.add(admin)
        db.commit()

token = security.criar_token_acesso({
    "sub": "tenant-admin-teste",
    "tenant_slug": "tenant-admin-teste",
    "email": "admin-identidade@teste.com",
    "role": "tenant_admin",
    "papel": "gestor",
    "perfil_operacional": "gestor",
    "papel_operacional": "gestor",
    "permissoes": ["*"],
    "nome": "Estabelecimento Teste",
})

with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

if os.environ["CENARIO_IDENTIDADE"] == "existente":
    assert resposta.status_code == 200, (
        "Administrador legitimo bloqueado. "
        f"HTTP {resposta.status_code}"
    )
    assert resposta.json()["papel"] == "gestor"
else:
    assert resposta.status_code in (401, 403), (
        "Falha de identidade: cadastro administrativo "
        f"inexistente recebeu HTTP {resposta.status_code}"
    )
"""


@pytest.mark.parametrize(
    "cenario",
    ["existente", "inexistente"],
)
def test_identidade_administrador_jwt(cenario):
    ambiente = os.environ.copy()

    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["CENARIO_IDENTIDADE"] = cenario
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"

    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-jwt-test-only-identidade-"
        "nao-utilizar-em-producao-2026"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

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
