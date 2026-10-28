import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from routers import servico_profissional_router as modulo


@pytest.mark.parametrize(
    ("contexto", "permitido"),
    [
        ({"papel": "gestor"}, True),
        ({"papel": "profissional", "permissoes": ["gerenciar_servicos"]}, True),
        ({"papel": "profissional", "permissoes": ["*"]}, True),
        ({"papel": "profissional", "permissoes": []}, False),
    ],
)
def test_vinculacao_respeita_permissao(monkeypatch, contexto, permitido):
    app = FastAPI()
    app.include_router(modulo.router)

    chamadas = []

    def substituir(db, tenant_slug, servico_id, profissional_ids):
        chamadas.append((tenant_slug, servico_id, profissional_ids))
        return [{"id": 7, "nome": "Profissional"}]

    monkeypatch.setattr(
        modulo.servico_profissional_service,
        "substituir_profissionais_do_servico",
        substituir,
    )

    app.dependency_overrides[modulo.get_db] = lambda: object()
    app.dependency_overrides[modulo.validar_tenant_logado] = (
        lambda: "tenant-a"
    )
    app.dependency_overrides[modulo.obter_contexto_usuario_logado] = (
        lambda: contexto
    )

    with TestClient(app) as cliente:
        resposta = cliente.put(
            "/api/tenant-a/servicos/5/profissionais",
            json={"profissional_ids": [7]},
        )

    if permitido:
        assert resposta.status_code == 200, resposta.text
        assert chamadas == [("tenant-a", 5, [7])]
    else:
        assert resposta.status_code == 403, resposta.text
        assert chamadas == []


def test_vinculacao_rejeita_outro_tenant(monkeypatch):
    app = FastAPI()
    app.include_router(modulo.router)

    chamadas = []

    def substituir(*args, **kwargs):
        chamadas.append(True)
        return []

    def verificar_tenant(tenant_slug):
        if tenant_slug != "tenant-a":
            raise HTTPException(status_code=403, detail="Tenant proibido")
        return tenant_slug

    monkeypatch.setattr(
        modulo.servico_profissional_service,
        "substituir_profissionais_do_servico",
        substituir,
    )

    app.dependency_overrides[modulo.get_db] = lambda: object()
    app.dependency_overrides[modulo.validar_tenant_logado] = verificar_tenant
    app.dependency_overrides[modulo.obter_contexto_usuario_logado] = (
        lambda: {"papel": "gestor"}
    )

    with TestClient(app) as cliente:
        resposta = cliente.put(
            "/api/tenant-b/servicos/5/profissionais",
            json={"profissional_ids": [7]},
        )

    assert resposta.status_code == 403, resposta.text
    assert chamadas == []
