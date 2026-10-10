from types import SimpleNamespace

from pywebpush import WebPushException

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

def test_envia_push_de_cancelamento_para_admin(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Cancelamento",
            slug="tenant-cancelamento",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()
        db.refresh(empresa)

        subscription = models.PushSubscription(
            barbearia_id=empresa.id,
            endpoint="https://push.example/cancelamento",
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
            id=77,
            barbearia_slug="tenant-cancelamento",
            cliente_nome="Ricardo",
            servico="Corte",
            data=SimpleNamespace(
                strftime=lambda formato:
                    "10/10/2026"
            ),
            horario="15:30",
            motivo_cancelamento="Imprevisto",
        )

        resultado = (
            push_notification_service
            .notificar_cancelamento_agendamento_admin(
                db=db,
                agendamento=agendamento,
            )
        )

        assert resultado["enviadas"] == 1
        assert resultado["falhas"] == 0
        assert len(envios) == 1

        payload = envios[0]["data"]

        assert "Agendamento cancelado" in payload
        assert "Ricardo" in payload
        assert "Corte" in payload
        assert "15:30" in payload
        assert "Imprevisto" in payload

        assert (
            '"tag": "bitsagenda-cancelamento-77"'
            in payload
        )

        assert '"renotify": true' in payload

    finally:
        db.close()

def test_envia_push_de_confirmacao_presenca_para_admin(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Confirmacao",
            slug="tenant-confirmacao",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()
        db.refresh(empresa)

        subscription = models.PushSubscription(
            barbearia_id=empresa.id,
            endpoint="https://push.example/confirmacao",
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
            id=88,
            barbearia_slug="tenant-confirmacao",
            cliente_nome="Ricardo",
            servico="Corte",
            data=SimpleNamespace(
                strftime=lambda formato:
                    "12/10/2026"
            ),
            horario="14:30",
        )

        resultado = (
            push_notification_service
            .notificar_confirmacao_presenca_admin(
                db=db,
                agendamento=agendamento,
            )
        )

        assert resultado["enviadas"] == 1
        assert resultado["falhas"] == 0
        assert len(envios) == 1

        payload = envios[0]["data"]

        assert "Presenca confirmada" in payload
        assert "Ricardo" in payload
        assert "Corte" in payload
        assert "12/10/2026" in payload
        assert "14:30" in payload

        assert (
            '"tag": "bitsagenda-confirmacao-presenca-88"'
            in payload
        )

        assert (
            "&secao=secao-agenda"
            in payload
        )

        assert '"renotify": true' in payload

    finally:
        db.close()

def test_envia_push_de_reagendamento_para_admin(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Reagendamento",
            slug="tenant-reagendamento",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()
        db.refresh(empresa)

        subscription = models.PushSubscription(
            barbearia_id=empresa.id,
            endpoint="https://push.example/reagendamento",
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

        data_antiga = SimpleNamespace(
            strftime=lambda formato:
                "12/10/2026"
        )

        agendamento = SimpleNamespace(
            id=99,
            barbearia_slug="tenant-reagendamento",
            cliente_nome="Ricardo",
            servico="Corte",
            data=SimpleNamespace(
                strftime=lambda formato:
                    "13/10/2026"
            ),
            horario="16:00",
        )

        resultado = (
            push_notification_service
            .notificar_reagendamento_agendamento_admin(
                db=db,
                agendamento=agendamento,
                data_anterior=data_antiga,
                horario_anterior="14:00",
            )
        )

        assert resultado["enviadas"] == 1
        assert resultado["falhas"] == 0
        assert len(envios) == 1

        payload = envios[0]["data"]

        assert "Agendamento reagendado" in payload
        assert "Ricardo" in payload
        assert "Corte" in payload

        assert "12/10/2026" in payload
        assert "14:00" in payload

        assert "13/10/2026" in payload
        assert "16:00" in payload

        assert (
            '"tag": "bitsagenda-reagendamento-99"'
            in payload
        )

        assert "&secao=secao-agenda" in payload
        assert '"renotify": true' in payload

    finally:
        db.close()

def test_push_410_desativa_subscription_admin(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Push Gone",
            slug="tenant-push-gone",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()
        db.refresh(empresa)

        subscription = models.PushSubscription(
            barbearia_id=empresa.id,
            endpoint="https://push.example/gone",
            p256dh="p256dh",
            auth="auth",
            contexto="admin",
            ativo=True,
        )

        db.add(subscription)
        db.commit()
        db.refresh(subscription)

        response = SimpleNamespace(
            status_code=410,
        )

        def fake_webpush(**kwargs):
            raise WebPushException(
                "subscription gone",
                response=response,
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
            id=501,
            barbearia_slug="tenant-push-gone",
            cliente_nome="Ricardo",
            servico="Corte",
            data=SimpleNamespace(
                strftime=lambda formato:
                    "10/10/2026"
            ),
            horario="15:00",
            motivo_cancelamento="Teste",
        )

        resultado = (
            push_notification_service
            .notificar_cancelamento_agendamento_admin(
                db=db,
                agendamento=agendamento,
            )
        )

        db.expire_all()

        subscription_db = (
            db.query(models.PushSubscription)
            .filter(
                models.PushSubscription.id
                == subscription.id
            )
            .one()
        )

        assert resultado["enviadas"] == 0
        assert resultado["falhas"] == 1
        assert resultado["desativadas"] == 1
        assert subscription_db.ativo is False

    finally:
        db.close()


def test_push_erro_inesperado_nao_quebra_fluxo(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Push Erro",
            slug="tenant-push-erro",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()
        db.refresh(empresa)

        subscription = models.PushSubscription(
            barbearia_id=empresa.id,
            endpoint="https://push.example/error",
            p256dh="p256dh",
            auth="auth",
            contexto="admin",
            ativo=True,
        )

        db.add(subscription)
        db.commit()
        db.refresh(subscription)

        def fake_webpush(**kwargs):
            raise RuntimeError(
                "falha simulada no provedor push"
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
            id=502,
            barbearia_slug="tenant-push-erro",
            cliente_nome="Ricardo",
            servico="Corte",
            data=SimpleNamespace(
                strftime=lambda formato:
                    "10/10/2026"
            ),
            horario="16:00",
            motivo_cancelamento="Teste",
        )

        resultado = (
            push_notification_service
            .notificar_cancelamento_agendamento_admin(
                db=db,
                agendamento=agendamento,
            )
        )

        db.expire_all()

        subscription_db = (
            db.query(models.PushSubscription)
            .filter(
                models.PushSubscription.id
                == subscription.id
            )
            .one()
        )

        assert resultado["enviadas"] == 0
        assert resultado["falhas"] == 1
        assert resultado["desativadas"] == 0

        # Erro temporario nao deve matar a subscription.
        assert subscription_db.ativo is True

    finally:
        db.close()


def test_novo_agendamento_410_desativa_subscription(
    monkeypatch,
):
    Session = criar_sessao()
    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Novo Gone",
            slug="tenant-novo-gone",
            plano_ativo=True,
        )

        db.add(empresa)
        db.commit()
        db.refresh(empresa)

        subscription = models.PushSubscription(
            barbearia_id=empresa.id,
            endpoint="https://push.example/new-gone",
            p256dh="p256dh",
            auth="auth",
            contexto="admin",
            ativo=True,
        )

        db.add(subscription)
        db.commit()
        db.refresh(subscription)

        response = SimpleNamespace(
            status_code=410,
        )

        def fake_webpush(**kwargs):
            raise WebPushException(
                "subscription gone",
                response=response,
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
            id=503,
            barbearia_slug="tenant-novo-gone",
            cliente_nome="Ricardo",
            servico="Corte",
            data=SimpleNamespace(
                strftime=lambda formato:
                    "10/10/2026"
            ),
            horario="17:00",
        )

        resultado = (
            push_notification_service
            .notificar_novo_agendamento_admin(
                db=db,
                agendamento=agendamento,
            )
        )

        db.expire_all()

        subscription_db = (
            db.query(models.PushSubscription)
            .filter(
                models.PushSubscription.id
                == subscription.id
            )
            .one()
        )

        assert resultado["enviadas"] == 0
        assert resultado["falhas"] == 1
        assert resultado["desativadas"] == 1
        assert subscription_db.ativo is False

    finally:
        db.close()
