from types import SimpleNamespace

import pytest

from services import push_notification_service


def criar_evento():
    return SimpleNamespace(
        id=10,
        barbearia_slug="tenant-a",
        evento="novo_agendamento",
    )


def test_outbox_entrega_payload_por_tenant(
    monkeypatch,
):
    recebido = {}

    def fake_enviar(
        *,
        db,
        tenant_slug,
        payload,
    ):
        recebido["db"] = db
        recebido["tenant_slug"] = tenant_slug
        recebido["payload"] = payload

        return {
            "enviadas": 1,
            "falhas": 0,
            "desativadas": 0,
        }

    monkeypatch.setattr(
        push_notification_service,
        "_enviar_payload_push_admin_por_tenant",
        fake_enviar,
    )

    db = object()

    resultado = (
        push_notification_service
        .entregar_evento_outbox_push(
            db,
            criar_evento(),
            {
                "title": "Novo agendamento",
                "body": "Teste",
            },
        )
    )

    assert resultado["enviadas"] == 1

    assert recebido["db"] is db

    assert (
        recebido["tenant_slug"]
        == "tenant-a"
    )

    assert (
        '"title": "Novo agendamento"'
        in recebido["payload"]
    )


def test_outbox_404_410_nao_agenda_retry(
    monkeypatch,
):
    def fake_enviar(
        *,
        db,
        tenant_slug,
        payload,
    ):
        return {
            "enviadas": 0,
            "falhas": 1,
            "desativadas": 1,
        }

    monkeypatch.setattr(
        push_notification_service,
        "_enviar_payload_push_admin_por_tenant",
        fake_enviar,
    )

    resultado = (
        push_notification_service
        .entregar_evento_outbox_push(
            object(),
            criar_evento(),
            {
                "title": "Teste",
            },
        )
    )

    assert resultado == {
        "enviadas": 0,
        "falhas": 1,
        "desativadas": 1,
    }


def test_outbox_falha_transitoria_total_agenda_retry(
    monkeypatch,
):
    def fake_enviar(
        *,
        db,
        tenant_slug,
        payload,
    ):
        return {
            "enviadas": 0,
            "falhas": 1,
            "desativadas": 0,
        }

    monkeypatch.setattr(
        push_notification_service,
        "_enviar_payload_push_admin_por_tenant",
        fake_enviar,
    )

    with pytest.raises(
        RuntimeError,
        match="Falha temporaria",
    ):
        (
            push_notification_service
            .entregar_evento_outbox_push(
                object(),
                criar_evento(),
                {
                    "title": "Teste",
                },
            )
        )


def test_outbox_sucesso_parcial_nao_duplica_push(
    monkeypatch,
):
    def fake_enviar(
        *,
        db,
        tenant_slug,
        payload,
    ):
        return {
            "enviadas": 1,
            "falhas": 1,
            "desativadas": 0,
        }

    monkeypatch.setattr(
        push_notification_service,
        "_enviar_payload_push_admin_por_tenant",
        fake_enviar,
    )

    resultado = (
        push_notification_service
        .entregar_evento_outbox_push(
            object(),
            criar_evento(),
            {
                "title": "Teste",
            },
        )
    )

    assert resultado["enviadas"] == 1
    assert resultado["falhas"] == 1


def test_outbox_sem_subscription_e_processavel(
    monkeypatch,
):
    def fake_enviar(
        *,
        db,
        tenant_slug,
        payload,
    ):
        return {
            "enviadas": 0,
            "falhas": 0,
            "desativadas": 0,
        }

    monkeypatch.setattr(
        push_notification_service,
        "_enviar_payload_push_admin_por_tenant",
        fake_enviar,
    )

    resultado = (
        push_notification_service
        .entregar_evento_outbox_push(
            object(),
            criar_evento(),
            {
                "title": "Teste",
            },
        )
    )

    assert resultado["enviadas"] == 0
    assert resultado["falhas"] == 0
