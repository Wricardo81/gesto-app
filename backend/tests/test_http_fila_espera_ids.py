import pytest

import models
from routers import fila_espera_router

from test_http_fila_espera import (
    ambiente_http_fila,
    cabecalho,
    criar_item,
)


@pytest.fixture()
def ambiente_fila_com_identidades(ambiente_http_fila):
    Session = ambiente_http_fila["Session"]

    with Session() as db:
        engine = db.get_bind()

        models.ServicoBarbearia.__table__.create(
            bind=engine,
            checkfirst=True,
        )
        models.Profissional.__table__.create(
            bind=engine,
            checkfirst=True,
        )

        servico_a = models.ServicoBarbearia(
            barbearia_slug="tenant-a",
            nome="Corte Atualizado",
            preco=50,
            duracao=30,
        )
        profissional_a = models.Profissional(
            barbearia_slug="tenant-a",
            nome="Ana Silva",
        )

        servico_b = models.ServicoBarbearia(
            barbearia_slug="tenant-b",
            nome="Servico Externo",
            preco=80,
            duracao=30,
        )
        profissional_b = models.Profissional(
            barbearia_slug="tenant-b",
            nome="Profissional Externo",
        )

        db.add_all([
            servico_a,
            profissional_a,
            servico_b,
            profissional_b,
        ])
        db.commit()

        ids = {
            "servico_a": servico_a.id,
            "profissional_a": profissional_a.id,
            "servico_b": servico_b.id,
            "profissional_b": profissional_b.id,
        }

    return {
        **ambiente_http_fila,
        **ids,
    }


def _enviar_conversao(client, item_id, payload):
    return client.post(
        f"/api/tenant-a/admin/fila-espera/{item_id}/agendar",
        headers=cabecalho(
            tenant_slug="tenant-a",
            permissoes=["gerenciar_fila_espera"],
        ),
        json={
            "data": "2026-11-10",
            "horario": "10:30",
            **payload,
        },
    )


def test_conversao_ids_do_tenant_preserva_identidade(
    ambiente_fila_com_identidades,
    monkeypatch,
):
    ambiente = ambiente_fila_com_identidades
    Session = ambiente["Session"]
    item_id = criar_item(Session)

    capturado = []

    def criar_fake(db, tenant_slug, dados, commit=True):
        capturado.append({
            "tenant": tenant_slug,
            "servico_id": dados.servico_id,
            "profissional_id": dados.profissional_id,
            "servico": dados.servico,
            "profissional": dados.profissional,
        })
        return {"id": 9101, "status": "confirmado"}

    monkeypatch.setattr(
        fila_espera_router.agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    resposta = _enviar_conversao(
        ambiente["client"],
        item_id,
        {
            "servico_id": ambiente["servico_a"],
            "profissional_id": ambiente["profissional_a"],
            "profissional": "Ana",
        },
    )

    assert resposta.status_code == 201, resposta.text
    assert capturado == [{
        "tenant": "tenant-a",
        "servico_id": ambiente["servico_a"],
        "profissional_id": ambiente["profissional_a"],
        "servico": "Corte Atualizado",
        "profissional": "Ana Silva",
    }]

    with Session() as db:
        item = db.get(models.FilaEspera, item_id)
        assert item.status == "agendado"


@pytest.mark.parametrize(
    "campo,referencia",
    [
        ("profissional_id", "profissional_b"),
        ("servico_id", "servico_b"),
    ],
)
def test_conversao_rejeita_id_de_outro_tenant(
    ambiente_fila_com_identidades,
    monkeypatch,
    campo,
    referencia,
):
    ambiente = ambiente_fila_com_identidades
    Session = ambiente["Session"]
    item_id = criar_item(Session)

    chamadas = []

    def criar_fake(db, tenant_slug, dados, commit=True):
        chamadas.append(True)
        return {"id": 9102, "status": "confirmado"}

    monkeypatch.setattr(
        fila_espera_router.agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    payload = {
        "servico_id": ambiente["servico_a"],
        "profissional_id": ambiente["profissional_a"],
        "profissional": "Ana",
    }
    payload[campo] = ambiente[referencia]

    resposta = _enviar_conversao(
        ambiente["client"],
        item_id,
        payload,
    )

    assert resposta.status_code == 404, resposta.text
    assert chamadas == []

    with Session() as db:
        item = db.get(models.FilaEspera, item_id)
        assert item is not None
        assert item.status == "aguardando"
        assert item.agendado_em is None

def test_conversao_por_id_sem_nome_profissional(
    ambiente_fila_com_identidades,
    monkeypatch,
):
    ambiente = ambiente_fila_com_identidades
    Session = ambiente["Session"]
    item_id = criar_item(Session)

    capturado = []

    def criar_fake(db, tenant_slug, dados, commit=True):
        capturado.append({
            "tenant": tenant_slug,
            "servico_id": dados.servico_id,
            "profissional_id": dados.profissional_id,
            "servico": dados.servico,
            "profissional": dados.profissional,
        })
        return {"id": 9103, "status": "confirmado"}

    monkeypatch.setattr(
        fila_espera_router.agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    resposta = _enviar_conversao(
        ambiente["client"],
        item_id,
        {
            "servico_id": ambiente["servico_a"],
            "profissional_id": ambiente["profissional_a"],
        },
    )

    assert resposta.status_code == 201, resposta.text

    assert capturado == [{
        "tenant": "tenant-a",
        "servico_id": ambiente["servico_a"],
        "profissional_id": ambiente["profissional_a"],
        "servico": "Corte Atualizado",
        "profissional": "Ana Silva",
    }]

    with Session() as db:
        item = db.get(models.FilaEspera, item_id)
        assert item.status == "agendado"

@pytest.mark.parametrize(
    "campo",
    ["profissional_id", "servico_id"],
)
def test_conversao_rejeita_id_inexistente_sem_fallback(
    ambiente_fila_com_identidades,
    monkeypatch,
    campo,
):
    ambiente = ambiente_fila_com_identidades
    Session = ambiente["Session"]
    item_id = criar_item(Session)

    chamadas = []

    def criar_fake(db, tenant_slug, dados, commit=True):
        chamadas.append(True)
        return {"id": 9104, "status": "confirmado"}

    monkeypatch.setattr(
        fila_espera_router.agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    payload = {
        "servico_id": ambiente["servico_a"],
        "profissional_id": ambiente["profissional_a"],
        "profissional": "Ana Silva",
    }

    # Um ID positivo inexistente, mesmo com nome valido.
    payload[campo] = 999999999

    resposta = _enviar_conversao(
        ambiente["client"],
        item_id,
        payload,
    )

    assert resposta.status_code == 404, resposta.text
    assert chamadas == []

    with Session() as db:
        item = db.get(models.FilaEspera, item_id)
        assert item is not None
        assert item.status == "aguardando"
        assert item.agendado_em is None
