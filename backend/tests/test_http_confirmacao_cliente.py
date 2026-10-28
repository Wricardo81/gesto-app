from datetime import (
    date,
    timedelta,
)

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from main import app
from routers import agendamento_router


@pytest.fixture()
def ambiente_confirmacao_http(
    monkeypatch,
):
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    models.Agendamento.__table__.create(
        bind=engine,
        checkfirst=True,
    )


    models.OutboxPush.__table__.create(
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

    app.dependency_overrides[
        agendamento_router.get_db
    ] = override_get_db

    hoje = date.today()
    futuro = hoje + timedelta(days=2)
    passado = hoje - timedelta(days=1)

    db = Session()

    try:
        registros = [
            models.Agendamento(
                id=7101,
                codigo_publico="confirmar-ok",
                barbearia_slug="tenant-a",
                cliente_nome="Cliente Futuro",
                telefone_cliente="81999999999",
                servico="Corte",
                profissional="Ana",
                data=futuro,
                horario="15:00",
                valor=50,
                status="confirmado",
            ),
            models.Agendamento(
                id=7102,
                codigo_publico="confirmar-cancelado",
                barbearia_slug="tenant-a",
                cliente_nome="Cliente Cancelado",
                telefone_cliente="81888888888",
                servico="Barba",
                profissional="Ana",
                data=futuro,
                horario="16:00",
                valor=40,
                status="cancelado",
            ),
            models.Agendamento(
                id=7103,
                codigo_publico="confirmar-concluido",
                barbearia_slug="tenant-a",
                cliente_nome="Cliente Concluido",
                telefone_cliente="81777777777",
                servico="Corte",
                profissional="Ana",
                data=futuro,
                horario="17:00",
                valor=60,
                status="concluido",
            ),
            models.Agendamento(
                id=7104,
                codigo_publico="confirmar-faltou",
                barbearia_slug="tenant-a",
                cliente_nome="Cliente Falta",
                telefone_cliente="81666666666",
                servico="Corte",
                profissional="Ana",
                data=futuro,
                horario="18:00",
                valor=60,
                status="faltou",
            ),
            models.Agendamento(
                id=7105,
                codigo_publico="confirmar-passado",
                barbearia_slug="tenant-a",
                cliente_nome="Cliente Passado",
                telefone_cliente="81555555555",
                servico="Corte",
                profissional="Ana",
                data=passado,
                horario="10:00",
                valor=60,
                status="confirmado",
            ),
            models.Agendamento(
                id=7106,
                codigo_publico="confirmar-outro-tenant",
                barbearia_slug="tenant-b",
                cliente_nome="Outro Tenant",
                telefone_cliente="81444444444",
                servico="Corte",
                profissional="Ana",
                data=futuro,
                horario="19:00",
                valor=60,
                status="confirmado",
            ),
        ]

        db.add_all(registros)
        db.commit()

    finally:
        db.close()

    envios_push = []

    def fake_notificar_confirmacao_presenca_admin(
        **kwargs,
    ):
        envios_push.append(
            kwargs["agendamento"].id
        )

        return {
            "enviadas": 1,
            "falhas": 0,
            "desativadas": 0,
        }

    monkeypatch.setattr(
        agendamento_router.push_notification_service,
        "notificar_confirmacao_presenca_admin",
        fake_notificar_confirmacao_presenca_admin,
    )

    client = TestClient(app)

    try:
        yield {
            "client": client,
            "Session": Session,
            "envios_push": envios_push,
        }

    finally:
        app.dependency_overrides.pop(
            agendamento_router.get_db,
            None,
        )

        engine.dispose()


def url(
    codigo: str,
    tenant: str = "tenant-a",
):
    return (
        f"/api/{tenant}/agendamentos/publico/"
        f"{codigo}/confirmar-presenca"
    )


def payload(
    telefone: str = "(81) 99999-9999",
):
    return {
        "telefone_cliente": telefone,
    }


def test_cliente_confirma_presenca(
    ambiente_confirmacao_http,
):
    client = ambiente_confirmacao_http["client"]
    Session = ambiente_confirmacao_http["Session"]

    resposta = client.put(
        url("confirmar-ok"),
        json=payload(),
    )

    assert resposta.status_code == 200

    db_outbox = Session()

    try:
        eventos_outbox = (
            db_outbox.query(models.OutboxPush)
            .filter(
                models.OutboxPush.agendamento_id == 7101
            )
            .all()
        )

        assert len(eventos_outbox) == 1

        assert (
            eventos_outbox[0].chave_idempotencia
            == "confirmacao-presenca:7101"
        )

    finally:
        db_outbox.close()

    dados = resposta.json()

    assert (
        dados["mensagem"]
        == "Presenca confirmada com sucesso."
    )

    agendamento = dados["agendamento"]

    assert agendamento["status"] == "confirmado"
    assert agendamento["confirmado_cliente_em"]
    assert (
        agendamento["confirmacao_cliente_origem"]
        == "publico"
    )

    db = Session()

    try:
        registro = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id == 7101
            )
            .one()
        )

        assert registro.status == "confirmado"
        assert registro.confirmado_cliente_em is not None
        assert (
            registro.confirmacao_cliente_origem
            == "publico"
        )

    finally:
        db.close()


def test_confirmacao_repetida_e_idempotente(
    ambiente_confirmacao_http,
):
    client = ambiente_confirmacao_http["client"]
    Session = ambiente_confirmacao_http["Session"]

    primeira = client.put(
        url("confirmar-ok"),
        json=payload(),
    )

    assert primeira.status_code == 200

    primeiro_timestamp = (
        primeira.json()["agendamento"]
        ["confirmado_cliente_em"]
    )

    segunda = client.put(
        url("confirmar-ok"),
        json=payload(),
    )

    assert segunda.status_code == 200

    dados = segunda.json()

    assert (
        dados["mensagem"]
        == "Presenca ja estava confirmada."
    )

    assert (
        dados["agendamento"]
        ["confirmado_cliente_em"]
        == primeiro_timestamp
    )

    db_outbox = Session()

    try:
        eventos_outbox = (
            db_outbox.query(models.OutboxPush)
            .filter(
                models.OutboxPush.agendamento_id == 7101
            )
            .all()
        )

        assert len(eventos_outbox) == 1

        assert (
            eventos_outbox[0].chave_idempotencia
            == "confirmacao-presenca:7101"
        )

    finally:
        db_outbox.close()

    db = Session()

    try:
        registro = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id == 7101
            )
            .one()
        )

        assert (
            registro.confirmado_cliente_em
            .isoformat()
            == primeiro_timestamp
        )

    finally:
        db.close()


def test_rejeita_telefone_incorreto(
    ambiente_confirmacao_http,
):
    client = ambiente_confirmacao_http["client"]

    resposta = client.put(
        url("confirmar-ok"),
        json=payload("81911111111"),
    )

    assert resposta.status_code == 403


def test_rejeita_telefone_vazio(
    ambiente_confirmacao_http,
):
    client = ambiente_confirmacao_http["client"]

    resposta = client.put(
        url("confirmar-ok"),
        json=payload(""),
    )

    assert resposta.status_code == 422


def test_isolamento_por_tenant(
    ambiente_confirmacao_http,
):
    client = ambiente_confirmacao_http["client"]

    resposta = client.put(
        url(
            "confirmar-outro-tenant",
            tenant="tenant-a",
        ),
        json=payload("81444444444"),
    )

    assert resposta.status_code == 404


@pytest.mark.parametrize(
    ("codigo", "telefone"),
    [
        (
            "confirmar-cancelado",
            "81888888888",
        ),
        (
            "confirmar-concluido",
            "81777777777",
        ),
        (
            "confirmar-faltou",
            "81666666666",
        ),
        (
            "confirmar-passado",
            "81555555555",
        ),
    ],
)
def test_bloqueia_agendamento_inelegivel(
    ambiente_confirmacao_http,
    codigo,
    telefone,
):
    client = ambiente_confirmacao_http["client"]

    resposta = client.put(
        url(codigo),
        json=payload(telefone),
    )

    assert resposta.status_code == 403
