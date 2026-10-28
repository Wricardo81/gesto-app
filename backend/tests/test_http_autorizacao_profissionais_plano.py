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
from routers import profissional_router

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

Session = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)
database.SessaoLocal = Session

def get_db_teste():
    with Session() as db:
        yield db

app = FastAPI()

app.dependency_overrides[
    profissional_router.get_db
] = get_db_teste

app.include_router(profissional_router.router)

with Session() as db:
    for slug, email, plano in (
        ("tenant-essencial", "admin-e@teste.com", "essencial"),
        ("tenant-profissional", "admin-p@teste.com", "profissional"),
        ("tenant-externo", "admin-x@teste.com", "essencial"),
    ):
        db.add(models.Barbearia(
            slug=slug,
            nome=slug,
            email=email,
            senha_hash="hash-ficticio",
            plano_codigo=plano,
            plano_nome=plano,
            plano_ativo=True,
        ))

    db.commit()

    operacional = models.UsuarioOperacional(
        barbearia_slug="tenant-essencial",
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

    for slug, total in (
        ("tenant-essencial", 2),
        ("tenant-profissional", 8),
    ):
        for numero in range(1, total + 1):
            db.add(models.Profissional(
                barbearia_slug=slug,
                nome=f"Profissional {numero}",
                comissao_tipo="nenhuma",
                comissao_valor=0,
            ))

    db.commit()

cenario = os.environ["CENARIO"]

if cenario == "essencial_limite":
    tenant_token = "tenant-essencial"
    tenant_rota = "tenant-essencial"
    email = "admin-e@teste.com"
    papel = "gestor"

elif cenario == "profissional_limite":
    tenant_token = "tenant-profissional"
    tenant_rota = "tenant-profissional"
    email = "admin-p@teste.com"
    papel = "gestor"

elif cenario == "tenant_cruzado":
    tenant_token = "tenant-essencial"
    tenant_rota = "tenant-externo"
    email = "admin-e@teste.com"
    papel = "gestor"

elif cenario == "prestador_administra_equipe":
    tenant_token = "tenant-essencial"
    tenant_rota = "tenant-essencial"
    email = "prestador@teste.com"
    papel = "prestador"

else:
    raise AssertionError("Cenario desconhecido.")

payload = {
    "sub": tenant_token,
    "tenant_slug": tenant_token,
    "email": email,
    "role": "tenant_admin",
    "papel": papel,
    "perfil_operacional": papel,
    "papel_operacional": papel,
    "permissoes": (
        ["*"] if papel == "gestor"
        else ["ver_agenda_propria"]
    ),
    "tipo_conta": (
        "tenant_admin" if papel == "gestor"
        else "usuario_operacional"
    ),
}

if papel == "prestador":
    payload["usuario_operacional_id"] = operacional_id

token = security.criar_token_acesso(payload)

with TestClient(app) as client:
    resposta = client.post(
        f"/api/{tenant_rota}/profissionais",
        json={"nome": "Novo Profissional"},
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code == 403, (
    f"{cenario}: esperado HTTP 403, recebido "
    f"HTTP {resposta.status_code}: {resposta.text[:300]}"
)

if cenario in ("essencial_limite", "profissional_limite"):
    assert (
        resposta.json().get("detail", {}).get("codigo")
        == "LIMITE_PROFISSIONAIS_PLANO"
    )

with Session() as db:
    total = (
        db.query(models.Profissional)
        .filter(models.Profissional.barbearia_slug == tenant_rota)
        .count()
    )

    esperado = {
        "essencial_limite": 2,
        "profissional_limite": 8,
        "tenant_cruzado": 0,
        "prestador_administra_equipe": 2,
    }[cenario]

    assert total == esperado, (
        f"{cenario}: quantidade alterada indevidamente: {total}"
    )
"""


@pytest.mark.parametrize(
    "cenario",
    [
        "essencial_limite",
        "profissional_limite",
        "tenant_cruzado",
        "prestador_administra_equipe",
    ],
)
def test_http_autorizacao_profissionais(cenario):
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "CENARIO": cenario,
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-profissionais-http-"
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
