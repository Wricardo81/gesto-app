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

with Session() as db:
    db.add(models.Barbearia(
        slug="tenant-a",
        nome="Empresa Teste",
        email="admin@teste.com",
        senha_hash="hash-ficticio",
    ))

    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Prestador Teste",
        email="prestador@teste.com",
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

app = FastAPI()

@app.get("/teste/identidade")
def identidade(
    contexto=Depends(security.obter_contexto_usuario_logado),
):
    return {
        "papel": contexto["papel"],
        "tenant_slug": contexto["tenant_slug"],
        "usuario_operacional_id": contexto["usuario_operacional_id"],
    }

cenario = os.environ["CENARIO"]

payload = {
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "role": "tenant_admin",
    "papel": "prestador",
    "perfil_operacional": "prestador",
    "papel_operacional": "prestador",
    "permissoes": ["ver_agenda_propria"],
    "profissional_nome": "Profissional Teste",
}

if cenario == "operacional_valido":
    payload["email"] = "prestador@teste.com"
    payload["usuario_operacional_id"] = usuario_id

elif cenario == "operacional_sem_id":
    # Simula emissao inconsistente com indicios operacionais,
    # mas identidade de e-mail de administrador.
    payload["email"] = "admin@teste.com"

else:
    raise AssertionError("Cenario desconhecido.")

token = security.criar_token_acesso(payload)

with TestClient(app) as client:
    resposta = client.get(
        "/teste/identidade",
        headers={"Authorization": f"Bearer {token}"},
    )

if cenario == "operacional_valido":
    assert resposta.status_code == 200, (
        f"Operacional legitimo bloqueado: {resposta.status_code}"
    )
    assert resposta.json()["papel"] == "prestador"
    assert resposta.json()["usuario_operacional_id"] == usuario_id

else:
    assert resposta.status_code in (401, 403), (
        "JWT com indicios operacionais e sem identificador "
        f"foi aceito: HTTP {resposta.status_code}"
    )
"""


@pytest.mark.parametrize(
    "cenario",
    [
        "operacional_valido",
        "operacional_sem_id",
    ],
)
def test_http_jwt_operacional_incompleto(cenario):
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "CENARIO": cenario,
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-jwt-incompleto-"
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
