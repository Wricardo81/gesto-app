import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]


def test_usuario_desativado_nao_pode_reutilizar_jwt():
    script = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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

# A autenticacao importa SessaoLocal dentro da funcao.
# Substituimos somente neste processo de teste.
import database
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

usuario_id = None

with Session() as db:
    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Operacional de Teste",
        email="operacional-revogacao@teste.com",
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

token = security.criar_token_acesso({
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "email": "operacional-revogacao@teste.com",
    "role": "tenant_admin",
    "papel": "prestador",
    "perfil_operacional": "prestador",
    "papel_operacional": "prestador",
    "permissoes": ["ver_agenda_propria"],
    "usuario_operacional_id": usuario_id,
})

with Session() as db:
    usuario = db.get(models.UsuarioOperacional, usuario_id)
    assert usuario is not None
    usuario.ativo = False
    db.commit()

with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code in (401, 403), (
    "Falha de revogacao: usuario desativado "
    f"continua autenticado. HTTP {resposta.status_code}"
)
"""

    ambiente = os.environ.copy()
    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"
    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    # Segredo exclusivo do processo de testes.
    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-test-only-jwt-secret-"
        "revogacao-local-nao-utilizar-em-producao"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

    resultado = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )


def test_usuario_excluido_nao_pode_reutilizar_jwt():
    script = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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

# A autenticacao importa SessaoLocal dentro da funcao.
# Substituimos somente neste processo de teste.
import database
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

usuario_id = None

with Session() as db:
    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Operacional de Teste",
        email="operacional-revogacao@teste.com",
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

token = security.criar_token_acesso({
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "email": "operacional-revogacao@teste.com",
    "role": "tenant_admin",
    "papel": "prestador",
    "perfil_operacional": "prestador",
    "papel_operacional": "prestador",
    "permissoes": ["ver_agenda_propria"],
    "usuario_operacional_id": usuario_id,
})

with Session() as db:
    usuario = db.get(models.UsuarioOperacional, usuario_id)
    assert usuario is not None
    db.delete(usuario)
    db.commit()

with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code in (401, 403), (
    "Falha de revogacao: usuario desativado "
    f"continua autenticado. HTTP {resposta.status_code}"
)
"""

    ambiente = os.environ.copy()
    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"
    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    # Segredo exclusivo do processo de testes.
    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-test-only-jwt-secret-"
        "revogacao-local-nao-utilizar-em-producao"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

    resultado = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )



def test_papel_rebaixado_atualiza_contexto_do_jwt():
    script = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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

# A autenticacao importa SessaoLocal dentro da funcao.
# Substituimos somente neste processo de teste.
import database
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

usuario_id = None

with Session() as db:
    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Operacional de Teste",
        email="operacional-revogacao@teste.com",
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

token = security.criar_token_acesso({
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "email": "operacional-revogacao@teste.com",
    "role": "tenant_admin",
    "papel": "gestor",
    "perfil_operacional": "gestor",
    "papel_operacional": "gestor",
    "permissoes": ["*"],
    "usuario_operacional_id": usuario_id,
})

with Session() as db:
    usuario = db.get(models.UsuarioOperacional, usuario_id)
    assert usuario is not None
    usuario.papel = "prestador"
    usuario.permissoes_json = '["ver_agenda_propria"]'
    db.commit()

with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code == 200, (
    "Falha ao atualizar papel: "
    f"continua autenticado. HTTP {resposta.status_code}"
)
assert resposta.json()["papel"] == "prestador"

"""

    ambiente = os.environ.copy()
    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"
    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    # Segredo exclusivo do processo de testes.
    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-test-only-jwt-secret-"
        "revogacao-local-nao-utilizar-em-producao"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

    resultado = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )



def test_permissao_global_revogada_atualiza_contexto():
    script = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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

# A autenticacao importa SessaoLocal dentro da funcao.
# Substituimos somente neste processo de teste.
import database
database.SessaoLocal = Session

app = FastAPI()

@app.get("/api/auth/me")
def me(
    contexto=Depends(security.obter_contexto_usuario_logado),
):
    return {
        "papel": contexto["papel"],
        "tenant_slug": contexto["tenant_slug"],
        "permissoes": contexto["permissoes"],
    }

usuario_id = None

with Session() as db:
    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Operacional de Teste",
        email="operacional-revogacao@teste.com",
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

token = security.criar_token_acesso({
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "email": "operacional-revogacao@teste.com",
    "role": "tenant_admin",
    "papel": "prestador",
    "perfil_operacional": "prestador",
    "papel_operacional": "prestador",
    "permissoes": ["*"],
    "usuario_operacional_id": usuario_id,
})

with Session() as db:
    usuario = db.get(models.UsuarioOperacional, usuario_id)
    assert usuario is not None
    usuario.permissoes_json = '["ver_agenda_propria"]'
    db.commit()

with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code == 200, (
    "Falha de revogacao: usuario desativado "
    f"continua autenticado. HTTP {resposta.status_code}"
)
assert "*" not in resposta.json()["permissoes"]

"""

    ambiente = os.environ.copy()
    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"
    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    # Segredo exclusivo do processo de testes.
    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-test-only-jwt-secret-"
        "revogacao-local-nao-utilizar-em-producao"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

    resultado = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )


def test_administrador_principal_mantem_acesso_jwt():
    script = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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

# A autenticacao importa SessaoLocal dentro da funcao.
# Substituimos somente neste processo de teste.
import database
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

usuario_id = None

with Session() as db:
    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Operacional de Teste",
        email="operacional-revogacao@teste.com",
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

with Session() as db:
    administrador = models.Barbearia(
        slug="tenant-a",
        nome="Administrador Teste",
        email="operacional-revogacao@teste.com",
        senha_hash="hash-ficticio",
    )
    db.add(administrador)
    db.commit()

token = security.criar_token_acesso({
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "email": "operacional-revogacao@teste.com",
    "role": "tenant_admin",
    "papel": "gestor",
    "perfil_operacional": "gestor",
    "papel_operacional": "gestor",
    "permissoes": ["*"],
    # Token do administrador principal nao tem ID operacional.
})

with Session() as db:
    usuario = db.get(models.UsuarioOperacional, usuario_id)
    assert usuario is not None
    usuario.ativo = False
    db.commit()

with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code == 200, (
    "Falha de revogacao: usuario desativado "
    f"continua autenticado. HTTP {resposta.status_code}"
)
assert resposta.json()["papel"] == "gestor"

"""

    ambiente = os.environ.copy()
    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"
    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    # Segredo exclusivo do processo de testes.
    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-test-only-jwt-secret-"
        "revogacao-local-nao-utilizar-em-producao"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

    resultado = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )



def test_jwt_operacional_de_outro_tenant_e_rejeitado():
    script = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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

# A autenticacao importa SessaoLocal dentro da funcao.
# Substituimos somente neste processo de teste.
import database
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

usuario_id = None

with Session() as db:
    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Operacional de Teste",
        email="operacional-revogacao@teste.com",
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

token = security.criar_token_acesso({
    "sub": "tenant-a",
    "tenant_slug": "tenant-b",
    "email": "operacional-revogacao@teste.com",
    "role": "tenant_admin",
    "papel": "prestador",
    "perfil_operacional": "prestador",
    "papel_operacional": "prestador",
    "permissoes": ["ver_agenda_propria"],
    "usuario_operacional_id": usuario_id,
})


with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code in (401, 403), (
    "Falha de revogacao: usuario desativado "
    f"continua autenticado. HTTP {resposta.status_code}"
)
"""

    ambiente = os.environ.copy()
    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"
    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    # Segredo exclusivo do processo de testes.
    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-test-only-jwt-secret-"
        "revogacao-local-nao-utilizar-em-producao"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

    resultado = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )



def test_jwt_operacional_com_id_inexistente_e_rejeitado():
    script = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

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

# A autenticacao importa SessaoLocal dentro da funcao.
# Substituimos somente neste processo de teste.
import database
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

usuario_id = None

with Session() as db:
    usuario = models.UsuarioOperacional(
        barbearia_slug="tenant-a",
        nome="Operacional de Teste",
        email="operacional-revogacao@teste.com",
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

token = security.criar_token_acesso({
    "sub": "tenant-a",
    "tenant_slug": "tenant-a",
    "email": "operacional-revogacao@teste.com",
    "role": "tenant_admin",
    "papel": "prestador",
    "perfil_operacional": "prestador",
    "papel_operacional": "prestador",
    "permissoes": ["ver_agenda_propria"],
    "usuario_operacional_id": usuario_id + 999999,
})


with TestClient(app) as client:
    resposta = client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )

assert resposta.status_code in (401, 403), (
    "Falha de revogacao: usuario desativado "
    f"continua autenticado. HTTP {resposta.status_code}"
)
"""

    ambiente = os.environ.copy()
    ambiente["BITSAGENDA_TEST_BACKEND"] = str(BACKEND)
    ambiente["APP_ENV"] = "development"
    ambiente["DATABASE_URL"] = "sqlite://"
    ambiente["DATABASE_DIRECT_URL"] = "sqlite://"
    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    # Segredo exclusivo do processo de testes.
    ambiente["JWT_SECRET_KEY"] = (
        "bitsagenda-test-only-jwt-secret-"
        "revogacao-local-nao-utilizar-em-producao"
    )

    ambiente["WHATSAPP_TRANSPORT_MODE"] = "fake"
    ambiente["EMAIL_TRANSPORT_MODE"] = "fake"

    resultado = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )
