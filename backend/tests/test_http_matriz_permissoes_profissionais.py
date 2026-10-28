import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]

SCRIPT = '\nimport os\nimport sys\n\nsys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])\n\nfrom fastapi import FastAPI\nfrom fastapi.testclient import TestClient\nfrom sqlalchemy import create_engine\nfrom sqlalchemy.orm import sessionmaker\nfrom sqlalchemy.pool import StaticPool\n\nimport database\nimport models\nimport security\nfrom database import Base\nfrom routers import profissional_router\n\nengine = create_engine(\n    "sqlite://",\n    connect_args={"check_same_thread": False},\n    poolclass=StaticPool,\n)\n\nSession = sessionmaker(bind=engine)\nBase.metadata.create_all(bind=engine)\ndatabase.SessaoLocal = Session\n\ndef get_db_teste():\n    with Session() as db:\n        yield db\n\napp = FastAPI()\n\napp.dependency_overrides[\n    profissional_router.get_db\n] = get_db_teste\n\napp.include_router(profissional_router.router)\n\nwith Session() as db:\n    for slug, email, plano in (\n        ("tenant-essencial", "admin-e@teste.com", "essencial"),\n        ("tenant-profissional", "admin-p@teste.com", "profissional"),\n        ("tenant-externo", "admin-x@teste.com", "essencial"),\n    ):\n        db.add(models.Barbearia(\n            slug=slug,\n            nome=slug,\n            email=email,\n            senha_hash="hash-ficticio",\n            plano_codigo=plano,\n            plano_nome=plano,\n            plano_ativo=True,\n        ))\n\n    db.commit()\n\n    operacional = models.UsuarioOperacional(\n        barbearia_slug="tenant-essencial",\n        nome="Prestador Teste",\n        email="prestador@teste.com",\n        senha_hash="hash-ficticio",\n        papel="prestador",\n        permissoes_json=\'["ver_agenda_propria"]\',\n        profissional_nome="Prestador Teste",\n        ativo=True,\n    )\n\n    db.add(operacional)\n    db.commit()\n    db.refresh(operacional)\n    operacional_id = operacional.id\n\n    for slug, total in (\n        ("tenant-essencial", 2),\n        ("tenant-profissional", 8),\n    ):\n        for numero in range(1, total + 1):\n            db.add(models.Profissional(\n                barbearia_slug=slug,\n                nome=f"Profissional {numero}",\n                comissao_tipo="nenhuma",\n                comissao_valor=0,\n            ))\n\n    db.commit()\n\n\n\nperfil = os.environ["PERFIL"]\noperacao = os.environ["OPERACAO"]\n\nwith Session() as db:\n    empresa = (\n        db.query(models.Barbearia)\n        .filter(models.Barbearia.slug == "tenant-essencial")\n        .first()\n    )\n\n    assert empresa is not None\n\n    if perfil == "administrador":\n        email = "admin-e@teste.com"\n        papel = "gestor"\n        tipo_conta = "tenant_admin"\n        usuario_id = None\n\n    else:\n        papel = perfil\n        email = f"{perfil}@teste.com"\n        tipo_conta = "usuario_operacional"\n\n        if perfil == "prestador":\n            usuario_id = operacional_id\n            email = "prestador@teste.com"\n        else:\n            usuario = models.UsuarioOperacional(\n                barbearia_slug="tenant-essencial",\n                nome=f"Usuario {perfil}",\n                email=email,\n                senha_hash="hash-ficticio",\n                papel=perfil,\n                permissoes_json=\'["ver_agenda_propria"]\',\n                ativo=True,\n            )\n            db.add(usuario)\n            db.commit()\n            db.refresh(usuario)\n            usuario_id = usuario.id\n\n    profissional = (\n        db.query(models.Profissional)\n        .filter(\n            models.Profissional.barbearia_slug\n            == "tenant-essencial"\n        )\n        .order_by(models.Profissional.id)\n        .first()\n    )\n\n    assert profissional is not None\n    prof_id = profissional.id\n    comissao_original = profissional.comissao_tipo\n    valor_original = float(profissional.comissao_valor or 0)\n\npayload = {\n    "sub": "tenant-essencial",\n    "tenant_slug": "tenant-essencial",\n    "email": email,\n    "role": "tenant_admin",\n    "papel": papel,\n    "perfil_operacional": papel,\n    "papel_operacional": papel,\n    "permissoes": (\n        ["*"] if papel == "gestor"\n        else ["ver_agenda_propria"]\n    ),\n    "tipo_conta": tipo_conta,\n}\n\nif usuario_id is not None:\n    payload["usuario_operacional_id"] = usuario_id\n\ntoken = security.criar_token_acesso(payload)\n\nbase = "/api/tenant-essencial/profissionais"\ncabecalhos = {"Authorization": f"Bearer {token}"}\n\nwith TestClient(app) as client:\n    if operacao == "cadastro":\n        # Essencial ja possui duas vagas ocupadas.\n        # Para testar autorizacao com vaga disponivel,\n        # removemos um profissional apenas na fixture.\n        with Session() as db:\n            ultimo = (\n                db.query(models.Profissional)\n                .filter(\n                    models.Profissional.barbearia_slug\n                    == "tenant-essencial"\n                )\n                .order_by(models.Profissional.id.desc())\n                .first()\n            )\n            assert ultimo is not None\n            db.delete(ultimo)\n            db.commit()\n\n        resposta = client.post(\n            base,\n            json={"nome": "Profissional Matriz"},\n            headers=cabecalhos,\n        )\n\n    elif operacao == "comissao":\n        resposta = client.put(\n            f"{base}/{prof_id}/comissao",\n            json={\n                "comissao_tipo": "percentual",\n                "comissao_valor": 15,\n            },\n            headers=cabecalhos,\n        )\n\n    elif operacao == "exclusao":\n        resposta = client.delete(\n            f"{base}/{prof_id}",\n            headers=cabecalhos,\n        )\n    else:\n        raise AssertionError("Operacao desconhecida.")\n\nautorizado = papel == "gestor"\nesperado_http = 200 if autorizado else 403\n\nassert resposta.status_code == esperado_http, (\n    f"{perfil}/{operacao}: esperado HTTP {esperado_http}, "\n    f"recebido HTTP {resposta.status_code}: "\n    f"{resposta.text[:300]}"\n)\n\nwith Session() as db:\n    profissional_atual = (\n        db.query(models.Profissional)\n        .filter(\n            models.Profissional.id == prof_id,\n            models.Profissional.barbearia_slug\n            == "tenant-essencial",\n        )\n        .first()\n    )\n\n    if operacao == "exclusao":\n        assert (profissional_atual is None) == autorizado\n\n    elif operacao == "comissao":\n        assert profissional_atual is not None\n\n        if autorizado:\n            assert (\n                profissional_atual.comissao_tipo\n                == "percentual"\n            )\n            assert float(\n                profissional_atual.comissao_valor or 0\n            ) == 15\n        else:\n            assert (\n                profissional_atual.comissao_tipo\n                == comissao_original\n            )\n            assert float(\n                profissional_atual.comissao_valor or 0\n            ) == valor_original\n\n    elif operacao == "cadastro":\n        total = (\n            db.query(models.Profissional)\n            .filter(\n                models.Profissional.barbearia_slug\n                == "tenant-essencial"\n            )\n            .count()\n        )\n        assert total == (2 if autorizado else 1)\n'


@pytest.mark.parametrize(
    "perfil",
    ["administrador", "gestor", "recepcao", "prestador"],
)
@pytest.mark.parametrize(
    "operacao",
    ["cadastro", "comissao", "exclusao"],
)
def test_matriz_permissoes_profissionais(perfil, operacao):
    ambiente = os.environ.copy()
    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "PERFIL": perfil,
        "OPERACAO": operacao,
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-matriz-permissoes-"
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
