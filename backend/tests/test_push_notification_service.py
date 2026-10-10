from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from services import push_notification_service


def criar_sessao():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    models.Barbearia.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.PushSubscription.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )


def test_envia_push_para_admin_ativo(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Push",
            slug="tenant-push",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()
        db.refresh(empresa)

        subscription = models.PushSubscription(
            barbearia_id=empresa.id,
            endpoint="https://push.example/sub",
            p256dh="p256dh",
            auth="auth",
            contexto="admin",
            ativo=True,
        )

        db.add(subscription)
        db.commit()

        envios = []

        def fake_webpush(**kwargs):
            envios.append(kwargs)

            return SimpleNamespace(
                status_code=201,
            )

        monkeypatch.setattr(
            push_notification_service,
            "webpush",
            fake_webpush,
        )

        monkeypatch.setattr(
            push_notification_service.settings,
            "vapid_private_key",
            "private-test",
        )

        monkeypatch.setattr(
            push_notification_service.settings,
            "vapid_subject",
            "mailto:test@example.com",
        )

        agendamento = SimpleNamespace(
            id=99,
            barbearia_slug="tenant-push",
            cliente_nome="Ricardo",
            servico="Corte",
            profissional="Ana",
            data=SimpleNamespace(
                strftime=lambda formato:
                    "10/10/2026"
            ),
            horario="11:00",
        )

        resultado = (
            push_notification_service
            .notificar_novo_agendamento_admin(
                db=db,
                agendamento=agendamento,
            )
        )

        assert resultado["enviadas"] == 1
        assert resultado["falhas"] == 0
        assert len(envios) == 1

        payload = envios[0]["data"]

        assert "Novo agendamento" in payload
        assert "Ricardo" in payload
        assert "11:00" in payload
        assert (
            '"tag": "bitsagenda-novo-agendamento-99"'
            in payload
        )
        assert '"renotify": true' in payload

    finally:
        db.close()


def test_sem_subscription_nao_envia(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Sem Push",
            slug="tenant-sem-push",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()

        chamadas = []

        monkeypatch.setattr(
            push_notification_service,
            "webpush",
            lambda **kwargs:
                chamadas.append(kwargs),
        )

        monkeypatch.setattr(
            push_notification_service.settings,
            "vapid_private_key",
            "private-test",
        )

        agendamento = SimpleNamespace(
            id=1,
            barbearia_slug="tenant-sem-push",
            cliente_nome="Cliente",
            servico="Servico",
            data=None,
            horario="",
        )

        resultado = (
            push_notification_service
            .notificar_novo_agendamento_admin(
                db=db,
                agendamento=agendamento,
            )
        )

        assert resultado["enviadas"] == 0
        assert chamadas == []

    finally:
        db.close()
