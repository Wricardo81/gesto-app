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

    operacional = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Prestador Teste",
        email="prestador@teste.com",
        senha_hash="hash-ficticio",
        papel="prestador",
        permissoes_json='["ver_agenda_propria"]',
        profissional_nome="Prestador Teste",
        ativo=True,
    )

    db.add(operacional)
    db.commit()
    db.refresh(operacional)
    operacional_id = operacional.id

app = FastAPI()

@app.get("/teste/tenant")
def tenant(
    contexto=Depends(security.obter_contexto_usuario_logado),
):
    return {
        "papel": contexto["papel"],
        "tenant_slug": contexto["tenant_slug"],
    }

@app.get("/teste/master")
def master(
    contexto=Depends(security.obter_saas_admin_logado),
):
    return {"autorizado": True}

cenario = os.environ["CENARIO"]

if cenario == "admin_tipado":
    payload = {
        "sub": "tenant-a",
        "tenant_slug": "tenant-a",
        "email": "admin@teste.com",
        "role": "tenant_admin",
        "papel": "gestor",
        "tipo_conta": "tenant_admin",
    }
    rota = "/teste/tenant"
    permitido = True

elif cenario == "operacional_tipado":
    payload = {
        "sub": "tenant-a",
        "tenant_slug": "tenant-a",
        "email": "prestador@teste.com",
        "role": "tenant_admin",
        "papel": "prestador",
        "perfil_operacional": "prestador",
        "papel_operacional": "prestador",
        "usuario_operacional_id": operacional_id,
        "tipo_conta": "usuario_operacional",
    }
    rota = "/teste/tenant"
    permitido = True

elif cenario == "operacional_tipado_sem_id":
    payload = {
        "sub": "tenant-a",
        "tenant_slug": "tenant-a",
        "email": "admin@teste.com",
        "role": "tenant_admin",
        "papel": "gestor",
        "tipo_conta": "usuario_operacional",
    }
    rota = "/teste/tenant"
    permitido = False

elif cenario == "master_com_tipo_incompativel":
    payload = {
        "sub": "master@teste.com",
        "role": "saas_admin",
        "tipo_conta": "tenant_admin",
    }
    rota = "/teste/master"
    permitido = False

else:
    raise AssertionError("Cenario desconhecido.")

token = security.criar_token_acesso(payload)

with TestClient(app) as client:
    resposta = client.get(
        rota,
        headers={"Authorization": f"Bearer {token}"},
    )

if permitido:
    assert resposta.status_code == 200, (
        f"Acesso legitimo negado: HTTP {resposta.status_code}"
    )

    if cenario == "operacional_tipado":
        assert resposta.json()["papel"] == "prestador"
    else:
        assert resposta.json()["papel"] == "gestor"

else:
    assert resposta.status_code in (401, 403), (
        f"Identidade tipada inconsistente foi aceita: "
        f"HTTP {resposta.status_code}"
    )
"""


@pytest.mark.parametrize(
    "cenario",
    [
        "admin_tipado",
        "operacional_tipado",
        "operacional_tipado_sem_id",
        "master_com_tipo_incompativel",
    ],
)
def test_contrato_explicito_tipo_conta(cenario):
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "CENARIO": cenario,
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-tipo-conta-"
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
