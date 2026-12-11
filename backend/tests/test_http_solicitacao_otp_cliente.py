
"""Contratos HTTP de solicitacao OTP do cliente.

SQLite em memoria. Envio Meta sempre simulado.
"""

from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
import pytest

from database import Base
from main import app
from models import DesafioVerificacaoCliente
from routers import cliente_verificacao_router
from settings import get_settings


TENANT = "tenant-solicitacao-otp"
TELEFONE = "5581999990001"


@pytest.fixture()
def ambiente_solicitacao(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    def banco_teste():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[
        cliente_verificacao_router.get_db
    ] = banco_teste

    settings = get_settings()

    monkeypatch.setattr(
        settings,
        "cliente_otp_secret_key",
        "segredo-exclusivo-testes-solicitacao",
    )

    monkeypatch.setattr(
        settings,
        "whatsapp_access_token",
        "token-ficticio-exclusivo-de-teste",
    )

    monkeypatch.setattr(
        settings,
        "whatsapp_graph_api_version",
        "v23.0",
    )

    monkeypatch.setattr(
        settings,
        "whatsapp_transport_mode",
        "meta",
    )

    monkeypatch.setattr(
        settings,
        "whatsapp_otp_phone_number_id",
        "123456789",
    )

    monkeypatch.setattr(
        settings,
        "whatsapp_otp_template_name",
        "verificacao_cliente_teste",
    )

    # SQLite em memoria nao implementa advisory locks.
    # Apenas a aquisicao do lock e simulada nesta fixture.
    with patch(
        "routers.cliente_verificacao_router."
        "adquirir_bloqueio_solicitacao_otp",
        return_value=123,
    ):
        with TestClient(app) as client:
            yield client, engine

    app.dependency_overrides.pop(
        cliente_verificacao_router.get_db,
        None,
    )
    engine.dispose()


def solicitar(client):
    return client.post(
        f"/api/{TENANT}/cliente/verificacao/solicitar",
        json={"telefone": TELEFONE},
    )


def test_solicitacao_cria_desafio_sem_codigo_puro(
    ambiente_solicitacao,
):
    client, engine = ambiente_solicitacao

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
        return_value={
            "enviado": True,
            "provider": "meta",
            "provider_message_id": "mensagem-ficticia",
        },
    ) as envio:
        resposta = solicitar(client)

    assert resposta.status_code == 200
    assert envio.call_count == 1

    dados = resposta.json()
    assert "codigo" not in dados
    assert "token" not in dados
    assert "desafio_id" in dados

    with Session(engine) as db:
        desafios = db.query(DesafioVerificacaoCliente).all()
        assert len(desafios) == 1
        assert len(desafios[0].codigo_hash) == 64
        assert desafios[0].bloqueado_em is None
        assert desafios[0].usado_em is None


def test_solicitacao_repetida_respeita_intervalo(
    ambiente_solicitacao,
):
    client, engine = ambiente_solicitacao

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
        return_value={
            "enviado": True,
            "provider": "meta",
            "provider_message_id": "mensagem-ficticia",
        },
    ) as envio:
        primeira = solicitar(client)
        segunda = solicitar(client)

    assert primeira.status_code == 200
    assert segunda.status_code == 429
    assert envio.call_count == 1

    with Session(engine) as db:
        assert db.query(DesafioVerificacaoCliente).count() == 1


def test_sem_configuracao_nao_envia_otp(
    ambiente_solicitacao,
    monkeypatch,
):
    client, engine = ambiente_solicitacao

    monkeypatch.setattr(
        get_settings(),
        "whatsapp_otp_template_name",
        None,
    )

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
    ) as envio:
        resposta = solicitar(client)

    assert resposta.status_code == 503
    envio.assert_not_called()

    with Session(engine) as db:
        assert db.query(DesafioVerificacaoCliente).count() == 0


def test_falha_entrega_nao_revela_codigo(
    ambiente_solicitacao,
):
    client, engine = ambiente_solicitacao

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
        side_effect=RuntimeError(
            "Falha ficticia da Meta"
        ),
    ):
        resposta = solicitar(client)

    assert resposta.status_code in (502, 503)

    corpo = resposta.text.lower()
    assert "token-ficticio" not in corpo
    assert "123456" not in corpo

    with Session(engine) as db:
        desafios = db.query(DesafioVerificacaoCliente).all()
        assert len(desafios) == 1
        assert desafios[0].bloqueado_em is not None
        assert desafios[0].usado_em is None



def test_sem_chave_exclusiva_nao_envia_otp(
    ambiente_solicitacao,
    monkeypatch,
):
    client, engine = ambiente_solicitacao

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        None,
    )

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
    ) as envio:
        resposta = solicitar(client)

    assert resposta.status_code == 503
    envio.assert_not_called()

    with Session(engine) as db:
        assert db.query(DesafioVerificacaoCliente).count() == 0


def test_meta_sem_confirmacao_reverte_desafio(
    ambiente_solicitacao,
):
    client, engine = ambiente_solicitacao

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
        return_value={
            "enviado": False,
            "provider": "meta",
        },
    ) as envio:
        resposta = solicitar(client)

    assert resposta.status_code == 503
    envio.assert_called_once()
    dados = resposta.json()

    assert "codigo" not in dados
    assert "token" not in dados
    assert "desafio_id" not in dados
    assert "token-ficticio" not in resposta.text.lower()

    with Session(engine) as db:
        desafios = db.query(DesafioVerificacaoCliente).all()
        assert len(desafios) == 1
        assert desafios[0].bloqueado_em is not None
        assert desafios[0].usado_em is None


def test_transporte_diferente_de_meta_nao_envia(
    ambiente_solicitacao,
    monkeypatch,
):
    client, engine = ambiente_solicitacao

    monkeypatch.setattr(
        get_settings(),
        "whatsapp_transport_mode",
        "mock",
    )

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
    ) as envio:
        resposta = solicitar(client)

    assert resposta.status_code == 503
    envio.assert_not_called()

    with Session(engine) as db:
        assert db.query(DesafioVerificacaoCliente).count() == 0



def test_falha_meta_apos_commit_bloqueia_desafio(
    ambiente_solicitacao,
):
    client, engine = ambiente_solicitacao

    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
        side_effect=RuntimeError("Falha simulada Meta"),
    ) as envio:
        resposta = solicitar(client)

    assert resposta.status_code in (502, 503)
    envio.assert_called_once()

    with Session(engine) as db:
        desafios = db.query(DesafioVerificacaoCliente).all()

        # Depois da reserva persistida, a falha da Meta
        # deve invalidar o desafio, nao apenas executar rollback.
        assert len(desafios) == 1

        desafio = desafios[0]

        assert (
            desafio.bloqueado_em is not None
            or desafio.usado_em is not None
        ), "Desafio permaneceu utilizavel apos falha de entrega."
