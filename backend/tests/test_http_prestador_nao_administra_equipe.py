import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

SCRIPT = '\nimport os\nimport sys\n\nsys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])\n\nfrom fastapi import FastAPI\nfrom fastapi.testclient import TestClient\nfrom sqlalchemy import create_engine\nfrom sqlalchemy.orm import sessionmaker\nfrom sqlalchemy.pool import StaticPool\n\nimport database\nimport models\nimport security\nfrom database import Base\nfrom routers import profissional_router\n\nengine = create_engine(\n    "sqlite://",\n    connect_args={"check_same_thread": False},\n    poolclass=StaticPool,\n)\n\nSession = sessionmaker(bind=engine)\nBase.metadata.create_all(bind=engine)\ndatabase.SessaoLocal = Session\n\ndef get_db_teste():\n    with Session() as db:\n        yield db\n\napp = FastAPI()\n\napp.dependency_overrides[\n    profissional_router.get_db\n] = get_db_teste\n\napp.include_router(profissional_router.router)\n\nwith Session() as db:\n    for slug, email, plano in (\n        ("tenant-essencial", "admin-e@teste.com", "essencial"),\n        ("tenant-profissional", "admin-p@teste.com", "profissional"),\n        ("tenant-externo", "admin-x@teste.com", "essencial"),\n    ):\n        db.add(models.Barbearia(\n            slug=slug,\n            nome=slug,\n            email=email,\n            senha_hash="hash-ficticio",\n            plano_codigo=plano,\n            plano_nome=plano,\n            plano_ativo=True,\n        ))\n\n    db.commit()\n\n    operacional = models.UsuarioOperacional(\n        barbearia_slug="tenant-essencial",\n        nome="Prestador Teste",\n        email="prestador@teste.com",\n        senha_hash="hash-ficticio",\n        papel="prestador",\n        permissoes_json=\'["ver_agenda_propria"]\',\n        profissional_nome="Prestador Teste",\n        ativo=True,\n    )\n\n    db.add(operacional)\n    db.commit()\n    db.refresh(operacional)\n    operacional_id = operacional.id\n\n    for slug, total in (\n        ("tenant-essencial", 1),\n        ("tenant-profissional", 8),\n    ):\n        for numero in range(1, total + 1):\n            db.add(models.Profissional(\n                barbearia_slug=slug,\n                nome=f"Profissional {numero}",\n                comissao_tipo="nenhuma",\n                comissao_valor=0,\n            ))\n\n    db.commit()\n\ncenario = os.environ["CENARIO"]\n\nif cenario == "essencial_limite":\n    tenant_token = "tenant-essencial"\n    tenant_rota = "tenant-essencial"\n    email = "admin-e@teste.com"\n    papel = "gestor"\n\nelif cenario == "profissional_limite":\n    tenant_token = "tenant-profissional"\n    tenant_rota = "tenant-profissional"\n    email = "admin-p@teste.com"\n    papel = "gestor"\n\nelif cenario == "tenant_cruzado":\n    tenant_token = "tenant-essencial"\n    tenant_rota = "tenant-externo"\n    email = "admin-e@teste.com"\n    papel = "gestor"\n\nelif cenario == "prestador_administra_equipe":\n    tenant_token = "tenant-essencial"\n    tenant_rota = "tenant-essencial"\n    email = "prestador@teste.com"\n    papel = "prestador"\n\nelse:\n    raise AssertionError("Cenario desconhecido.")\n\npayload = {\n    "sub": tenant_token,\n    "tenant_slug": tenant_token,\n    "email": email,\n    "role": "tenant_admin",\n    "papel": papel,\n    "perfil_operacional": papel,\n    "papel_operacional": papel,\n    "permissoes": (\n        ["*"] if papel == "gestor"\n        else ["ver_agenda_propria"]\n    ),\n    "tipo_conta": (\n        "tenant_admin" if papel == "gestor"\n        else "usuario_operacional"\n    ),\n}\n\nif papel == "prestador":\n    payload["usuario_operacional_id"] = operacional_id\n\ntoken = security.criar_token_acesso(payload)\n\nwith TestClient(app) as client:\n    resposta = client.post(\n        f"/api/{tenant_rota}/profissionais",\n        json={"nome": "Novo Profissional"},\n        headers={"Authorization": f"Bearer {token}"},\n    )\n\nassert resposta.status_code == 403, (\n    f"{cenario}: esperado HTTP 403, recebido "\n    f"HTTP {resposta.status_code}: {resposta.text[:300]}"\n)\n\nif cenario in ("essencial_limite", "profissional_limite"):\n    assert (\n        resposta.json().get("detail", {}).get("codigo")\n        == "LIMITE_PROFISSIONAIS_PLANO"\n    )\n\nwith Session() as db:\n    total = (\n        db.query(models.Profissional)\n        .filter(models.Profissional.barbearia_slug == tenant_rota)\n        .count()\n    )\n\n    esperado = {\n        "essencial_limite": 2,\n        "profissional_limite": 8,\n        "tenant_cruzado": 0,\n        "prestador_administra_equipe": 1,\n    }[cenario]\n\n    assert total == esperado, (\n        f"{cenario}: quantidade alterada indevidamente: {total}"\n    )\n'


def test_prestador_nao_administra_equipe_com_vaga():
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "CENARIO": "prestador_administra_equipe",
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-teste-autorizacao-prestador-"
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
