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
def me(contexto=Depends(security.obter_contexto_usuario_logado)):
    return {
        "tenant_slug": contexto["tenant_slug"],
        "email": contexto["email"],
        "papel": contexto["papel"],
    }

cenario = os.environ["CENARIO_IDENTIDADE"]

with Session() as db:
    admin = models.Barbearia(
        slug="tenant-a",
        nome="Estabelecimento Teste",
        email="admin@teste.com",
        senha_hash="hash-ficticio",
    )
    db.add(admin)
    db.commit()

usuario_id = None

if cenario.startswith("operacional"):
    with Session() as db:
        usuario = models.UsuarioOperacional(
            barbearia_slug="tenant-a",
            nome="Operacional Teste",
            email="operacional@teste.com",
            senha_hash="hash-ficticio",
            papel="prestador",
            permissoes_json='["ver_agenda_propria"]',
            profissional_nome="Profissional Teste",
            ativo=True,
        )
        db.add(usuario)
        db.commit()
        db.refresh(usuario)
        usuario_id = usuario.id

payload = {
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "email": "admin@teste.com",
    "role": "tenant_admin",
    "papel": "gestor",
    "perfil_operacional": "gestor",
    "papel_operacional": "gestor",
    "permissoes": ["*"],
}

if cenario == "admin_email_divergente":
    payload["email"] = "outro@teste.com"

elif cenario == "admin_sub_divergente":
    payload["sub"] = "outro-tenant"

elif cenario == "operacional_id_invalido":
    payload.update({
        "usuario_operacional_id": "id-invalido",
        "email": "operacional@teste.com",
        "papel": "prestador",
        "perfil_operacional": "prestador",
        "papel_operacional": "prestador",
        "permissoes": ["ver_agenda_propria"],
    })

elif cenario == "operacional_email_antigo":
    payload.update({
        "usuario_operacional_id": usuario_id,
        "email": "email-antigo@teste.com",
        "papel": "prestador",
        "perfil_operacional": "prestador",
        "papel_operacional": "prestador",
        "permissoes": ["ver_agenda_propria"],
    })

token = security.criar_token_acesso(payload)

with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

if cenario == "operacional_email_antigo":
    assert resposta.status_code == 200, (
        f"HTTP inesperado: {resposta.status_code}"
    )
    assert resposta.json()["email"] == "operacional@teste.com"
else:
    assert resposta.status_code in (401, 403), (
        f"Identidade inconsistente aceita: HTTP {resposta.status_code}"
    )
"""


@pytest.mark.parametrize(
    "cenario",
    [
        "admin_email_divergente",
        "admin_sub_divergente",
        "operacional_id_invalido",
        "operacional_email_antigo",
    ],
)
def test_consistencia_identidade_jwt(cenario):
    ambiente = os.environ.copy()

    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["CENARIO_IDENTIDADE"] = cenario
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"

    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-jwt-test-only-consistencia-"
        "nao-utilizar-em-producao"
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
