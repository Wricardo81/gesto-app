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
    db.commit()

app = FastAPI()

@app.get("/teste/saas-master")
def saas_master(
    admin=Depends(security.obter_saas_admin_logado),
):
    return {"autorizado": True}

@app.get("/teste/tenant")
def tenant(
    contexto=Depends(security.obter_contexto_usuario_logado),
):
    return {
        "autorizado": True,
        "tenant_slug": contexto["tenant_slug"],
        "papel": contexto["papel"],
    }

tipo = os.environ["TIPO_TOKEN"]
destino = os.environ["DESTINO_HTTP"]

if tipo == "saas_admin":
    payload = {
        "sub": "master@teste.com",
        "role": "saas_admin",
    }
else:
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

token = security.criar_token_acesso(payload)

rota = (
    "/teste/saas-master"
    if destino == "master"
    else "/teste/tenant"
)

with TestClient(app) as client:
    resposta = client.get(
        rota,
        headers={"Authorization": f"Bearer {token}"},
    )

permitido = tipo == (
    "saas_admin" if destino == "master"
    else "tenant_admin"
)

if permitido:
    assert resposta.status_code == 200, (
        f"Acesso legitimo negado: HTTP {resposta.status_code}"
    )
    assert resposta.json()["autorizado"] is True
else:
    assert resposta.status_code in (401, 403), (
        "Isolamento violado: "
        f"{tipo} acessou {destino} "
        f"com HTTP {resposta.status_code}"
    )
"""


@pytest.mark.parametrize(
    "tipo,destino",
    [
        ("saas_admin", "master"),
        ("saas_admin", "tenant"),
        ("tenant_admin", "master"),
        ("tenant_admin", "tenant"),
    ],
)
def test_isolamento_http_saas_master(tipo, destino):
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "TIPO_TOKEN": tipo,
        "DESTINO_HTTP": destino,
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-isolamento-"
            "saas-master-nao-usar-producao"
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
        resultado.stdout + "\\n" + resultado.stderr
    )
