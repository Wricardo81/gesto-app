import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from main import app
from routers import push_router


@pytest.fixture()
def ambiente_push():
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

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    def override_get_db():
        db = Session()

        try:
            yield db
        finally:
            db.close()

    contexto = {
        "tenant_id": None,
        "tenant_slug": None,
    }

    def override_contexto_usuario():
        return {
            "sub": contexto["tenant_slug"],
            "email": "admin@teste.local",
            "role": "tenant_admin",
            "tenant_id": contexto["tenant_id"],
            "tenant_slug": contexto["tenant_slug"],
        }

    app.dependency_overrides[
        push_router.get_db
    ] = override_get_db

    app.dependency_overrides[
        push_router.obter_contexto_usuario_logado
    ] = override_contexto_usuario

    db = Session()

    try:
        tenant_a = models.Barbearia(
            nome="Tenant Push A",
            slug="tenant-push-a",
            plano_ativo=True,
        )

        tenant_b = models.Barbearia(
            nome="Tenant Push B",
            slug="tenant-push-b",
            plano_ativo=True,
        )

        db.add_all([
            tenant_a,
            tenant_b,
        ])

        db.commit()
        db.refresh(tenant_a)
        db.refresh(tenant_b)

        tenant_a_id = tenant_a.id
        tenant_b_id = tenant_b.id

    finally:
        db.close()

    contexto["tenant_id"] = tenant_a_id
    contexto["tenant_slug"] = "tenant-push-a"

    client = TestClient(app)

    try:
        yield {
            "client": client,
            "Session": Session,
            "contexto": contexto,
            "tenant_a_id": tenant_a_id,
            "tenant_b_id": tenant_b_id,
        }

    finally:
        app.dependency_overrides.pop(
            push_router.get_db,
            None,
        )

        app.dependency_overrides.pop(
            push_router.obter_contexto_usuario_logado,
            None,
        )


def payload_push(
    endpoint="https://push.example/subscription-a",
    p256dh="chave-p256dh-a",
    auth="chave-auth-a",
    contexto="admin",
):
    return {
        "endpoint": endpoint,
        "keys": {
            "p256dh": p256dh,
            "auth": auth,
        },
        "contexto": contexto,
    }


def test_cria_push_subscription(
    ambiente_push,
):
    client = ambiente_push["client"]
    Session = ambiente_push["Session"]

    resposta = client.post(
        "/api/push/subscriptions",
        json=payload_push(),
    )

    assert resposta.status_code == 200

    corpo = resposta.json()

    assert corpo["ok"] is True
    assert corpo["criado"] is True
    assert corpo["subscription"]["contexto"] == "admin"
    assert corpo["subscription"]["ativo"] is True

    db = Session()

    try:
        registro = (
            db.query(models.PushSubscription)
            .one()
        )

        assert (
            registro.barbearia_id
            == ambiente_push["tenant_a_id"]
        )

        assert (
            registro.endpoint
            == "https://push.example/subscription-a"
        )

        assert registro.ativo is True

    finally:
        db.close()


def test_cria_push_subscription_usando_apenas_tenant_slug(
    ambiente_push,
):
    client = ambiente_push["client"]
    Session = ambiente_push["Session"]
    contexto = ambiente_push["contexto"]

    contexto["tenant_id"] = None
    contexto["tenant_slug"] = "tenant-push-a"

    resposta = client.post(
        "/api/push/subscriptions",
        json=payload_push(
            endpoint=(
                "https://push.example/"
                "subscription-apenas-slug"
            ),
        ),
    )

    assert resposta.status_code == 200

    db = Session()

    try:
        registro = (
            db.query(models.PushSubscription)
            .filter(
                models.PushSubscription.endpoint
                == (
                    "https://push.example/"
                    "subscription-apenas-slug"
                )
            )
            .one()
        )

        assert (
            registro.barbearia_id
            == ambiente_push["tenant_a_id"]
        )

        assert registro.ativo is True

    finally:
        db.close()


def test_rejeita_tenant_slug_inexistente(
    ambiente_push,
):
    client = ambiente_push["client"]
    contexto = ambiente_push["contexto"]

    contexto["tenant_id"] = None
    contexto["tenant_slug"] = "tenant-inexistente"

    resposta = client.post(
        "/api/push/subscriptions",
        json=payload_push(
            endpoint=(
                "https://push.example/"
                "subscription-tenant-invalido"
            ),
        ),
    )

    assert resposta.status_code == 403

    assert (
        "tenant invalido"
        in resposta.json()["detail"].lower()
    )


def test_atualiza_push_subscription_existente(
    ambiente_push,
):
    client = ambiente_push["client"]
    Session = ambiente_push["Session"]

    primeira = client.post(
        "/api/push/subscriptions",
        json=payload_push(),
    )

    assert primeira.status_code == 200
    assert primeira.json()["criado"] is True

    segunda = client.post(
        "/api/push/subscriptions",
        json=payload_push(
            p256dh="chave-p256dh-atualizada",
            auth="chave-auth-atualizada",
        ),
    )

    assert segunda.status_code == 200
    assert segunda.json()["criado"] is False

    db = Session()

    try:
        registros = (
            db.query(models.PushSubscription)
            .all()
        )

        assert len(registros) == 1

        registro = registros[0]

        assert (
            registro.p256dh
            == "chave-p256dh-atualizada"
        )

        assert (
            registro.auth
            == "chave-auth-atualizada"
        )

        assert registro.ativo is True

    finally:
        db.close()


def test_remove_push_subscription(
    ambiente_push,
):
    client = ambiente_push["client"]
    Session = ambiente_push["Session"]

    criada = client.post(
        "/api/push/subscriptions",
        json=payload_push(),
    )

    assert criada.status_code == 200

    resposta = client.request(
        "DELETE",
        "/api/push/subscriptions",
        json={
            "endpoint":
                "https://push.example/subscription-a",
        },
    )

    assert resposta.status_code == 200

    corpo = resposta.json()

    assert corpo["ok"] is True
    assert corpo["removido"] is True

    db = Session()

    try:
        registro = (
            db.query(models.PushSubscription)
            .one()
        )

        assert registro.ativo is False

    finally:
        db.close()


def test_impede_subscription_de_outro_tenant(
    ambiente_push,
):
    client = ambiente_push["client"]
    contexto = ambiente_push["contexto"]

    primeira = client.post(
        "/api/push/subscriptions",
        json=payload_push(),
    )

    assert primeira.status_code == 200

    contexto["tenant_id"] = (
        ambiente_push["tenant_b_id"]
    )

    contexto["tenant_slug"] = "tenant-push-b"

    resposta = client.post(
        "/api/push/subscriptions",
        json=payload_push(
            p256dh="tentativa-outro-tenant",
            auth="tentativa-outro-tenant",
        ),
    )

    assert resposta.status_code == 409

    assert (
        "outro tenant"
        in resposta.json()["detail"].lower()
    )
