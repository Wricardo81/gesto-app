import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]

SCRIPT = '\nimport os\nimport sys\n\nsys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])\n\nfrom fastapi import FastAPI\nfrom fastapi.testclient import TestClient\nfrom sqlalchemy import create_engine\nfrom sqlalchemy.orm import sessionmaker\nfrom sqlalchemy.pool import StaticPool\n\nimport database\nimport models\nimport security\nfrom database import Base\nfrom routers import profissional_router\n\nengine = create_engine(\n    "sqlite://",\n    connect_args={"check_same_thread": False},\n    poolclass=StaticPool,\n)\n\nSession = sessionmaker(bind=engine)\nBase.metadata.create_all(bind=engine)\ndatabase.SessaoLocal = Session\n\ndef get_db_teste():\n    with Session() as db:\n        yield db\n\napp = FastAPI()\n\napp.dependency_overrides[\n    profissional_router.get_db\n] = get_db_teste\n\napp.include_router(profissional_router.router)\n\nwith Session() as db:\n    for slug, email, plano in (\n        ("tenant-essencial", "admin-e@teste.com", "essencial"),\n        ("tenant-profissional", "admin-p@teste.com", "profissional"),\n        ("tenant-externo", "admin-x@teste.com", "essencial"),\n    ):\n        db.add(models.Barbearia(\n            slug=slug,\n            nome=slug,\n            email=email,\n            senha_hash="hash-ficticio",\n            plano_codigo=plano,\n            plano_nome=plano,\n            plano_ativo=True,\n        ))\n\n    db.commit()\n\n    operacional = models.UsuarioOperacional(\n        barbearia_slug="tenant-essencial",\n        nome="Prestador Teste",\n        email="prestador@teste.com",\n        senha_hash="hash-ficticio",\n        papel="prestador",\n        permissoes_json=\'["ver_agenda_propria"]\',\n        profissional_nome="Prestador Teste",\n        ativo=True,\n    )\n\n    db.add(operacional)\n    db.commit()\n    db.refresh(operacional)\n    operacional_id = operacional.id\n\n    for slug, total in (\n        ("tenant-essencial", 2),\n        ("tenant-profissional", 8),\n    ):\n        for numero in range(1, total + 1):\n            db.add(models.Profissional(\n                barbearia_slug=slug,\n                nome=f"Profissional {numero}",\n                comissao_tipo="nenhuma",\n                comissao_valor=0,\n            ))\n\n    db.commit()\n\n\noperacao = os.environ["OPERACAO"]\n\npayload = {\n    "sub": "tenant-essencial",\n    "tenant_slug": "tenant-essencial",\n    "email": "prestador@teste.com",\n    "role": "tenant_admin",\n    "papel": "prestador",\n    "perfil_operacional": "prestador",\n    "papel_operacional": "prestador",\n    "permissoes": ["ver_agenda_propria"],\n    "tipo_conta": "usuario_operacional",\n    "usuario_operacional_id": operacional_id,\n}\n\ntoken = security.criar_token_acesso(payload)\n\nwith Session() as db:\n    profissional = (\n        db.query(models.Profissional)\n        .filter(\n            models.Profissional.barbearia_slug\n            == "tenant-essencial"\n        )\n        .order_by(models.Profissional.id)\n        .first()\n    )\n\n    assert profissional is not None\n\n    prof_id = profissional.id\n    comissao_original = profissional.comissao_tipo\n    valor_original = float(\n        profissional.comissao_valor or 0\n    )\n\nrota = (\n    f"/api/tenant-essencial/profissionais/{prof_id}"\n)\n\ncabecalhos = {\n    "Authorization": f"Bearer {token}"\n}\n\nwith TestClient(app) as client:\n    if operacao == "comissao":\n        resposta = client.put(\n            rota + "/comissao",\n            json={\n                "comissao_tipo": "percentual",\n                "comissao_valor": 15,\n            },\n            headers=cabecalhos,\n        )\n    elif operacao == "exclusao":\n        resposta = client.delete(\n            rota,\n            headers=cabecalhos,\n        )\n    else:\n        raise AssertionError("Operacao desconhecida.")\n\nwith Session() as db:\n    restante = (\n        db.query(models.Profissional)\n        .filter(\n            models.Profissional.id == prof_id,\n            models.Profissional.barbearia_slug\n            == "tenant-essencial",\n        )\n        .first()\n    )\n\n    assert resposta.status_code == 403, (\n        f"{operacao}: esperado HTTP 403, "\n        f"recebido HTTP {resposta.status_code}: "\n        f"{resposta.text[:300]}"\n    )\n\n    assert restante is not None, (\n        "Profissional excluido indevidamente."\n    )\n\n    assert restante.comissao_tipo == comissao_original, (\n        "Tipo de comissao alterado indevidamente."\n    )\n\n    assert float(restante.comissao_valor or 0) == valor_original, (\n        "Valor da comissao alterado indevidamente."\n    )\n'


@pytest.mark.parametrize(
    "operacao",
    ["comissao", "exclusao"],
)
def test_prestador_nao_pode_administrar_equipe(operacao):
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "OPERACAO": operacao,
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-gestao-equipe-"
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
        resultado.stdout + "\\n" + resultado.stderr
    )
