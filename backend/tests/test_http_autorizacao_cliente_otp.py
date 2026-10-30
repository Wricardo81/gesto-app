
"""Contratos de autorizacao HTTP da consulta de agendamentos.

Os testes utilizam FastAPI TestClient e SQLite em memoria.
Nenhum banco operacional deve ser utilizado.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from main import app
from database import Base
from models import SessaoVerificadaCliente
from routers import agendamento_router
from services import cliente_verificacao_service as servico


TENANT = "tenant-http-otp"
TELEFONE = "5581999990001"
CHAVE = "segredo-isolado-exclusivo-dos-testes"


@pytest.fixture()
def ambiente_http(monkeypatch):
    from settings import get_settings

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        CHAVE,
    )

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
        agendamento_router.get_db
    ] = banco_teste

    client = TestClient(app)

    try:
        yield client, engine
    finally:
        client.close()
        app.dependency_overrides.pop(
            agendamento_router.get_db, None
        )
        engine.dispose()


def url(telefone=TELEFONE, tenant=TENANT):
    return (
        f"/api/{tenant}/agendamentos/publico"
        f"?telefone={telefone}"
    )


def test_telefone_sozinho_nao_autoriza(ambiente_http):
    client, _ = ambiente_http

    resposta = client.get(url())

    assert resposta.status_code in (401, 403)


def test_token_inventado_nao_autoriza(ambiente_http):
    client, _ = ambiente_http

    resposta = client.get(
        url(),
        headers={
            "Authorization": "Bearer token-inventado",
        },
    )

    assert resposta.status_code in (401, 403)


def test_token_de_outro_tenant_nao_autoriza(ambiente_http):
    client, engine = ambiente_http

    token = servico.gerar_token_sessao_cliente()

    momento = datetime.now(UTC).replace(tzinfo=None)

    with Session(engine) as db:
        db.add(
            SessaoVerificadaCliente(
                barbearia_slug="outro-tenant",
                telefone_cliente=TELEFONE,
                token_hash=servico.calcular_hash_sessao_cliente(
                    token=token,
                    tenant_slug="outro-tenant",
                    chave_secreta=CHAVE,
                ),
                criado_em=momento,
                expira_em=momento + timedelta(minutes=30),
            )
        )
        db.commit()

    resposta = client.get(
        url(),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code in (401, 403)


def test_token_expirado_nao_autoriza(ambiente_http):
    client, engine = ambiente_http

    token = servico.gerar_token_sessao_cliente()

    momento = datetime.now(UTC).replace(tzinfo=None)

    with Session(engine) as db:
        db.add(
            SessaoVerificadaCliente(
                barbearia_slug=TENANT,
                telefone_cliente=TELEFONE,
                token_hash=servico.calcular_hash_sessao_cliente(
                    token=token,
                    tenant_slug=TENANT,
                    chave_secreta=CHAVE,
                ),
                criado_em=momento - timedelta(hours=1),
                expira_em=momento - timedelta(minutes=1),
            )
        )
        db.commit()

    resposta = client.get(
        url(),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code in (401, 403)



def test_sessao_valida_autoriza_proprio_telefone(
    ambiente_http,
    monkeypatch,
):
    from settings import get_settings

    client, engine = ambiente_http
    token = servico.gerar_token_sessao_cliente()
    momento = datetime.now(UTC).replace(tzinfo=None)

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        CHAVE,
    )

    with Session(engine) as db:
        db.add(
            SessaoVerificadaCliente(
                barbearia_slug=TENANT,
                telefone_cliente=TELEFONE,
                token_hash=servico.calcular_hash_sessao_cliente(
                    token=token,
                    tenant_slug=TENANT,
                    chave_secreta=CHAVE,
                ),
                criado_em=momento,
                expira_em=momento + timedelta(minutes=30),
            )
        )
        db.commit()

    resposta = client.get(
        url(),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200
    assert isinstance(resposta.json(), (list, dict))


def test_sessao_valida_nao_autoriza_outro_telefone(
    ambiente_http,
    monkeypatch,
):
    from settings import get_settings

    client, engine = ambiente_http
    token = servico.gerar_token_sessao_cliente()
    momento = datetime.now(UTC).replace(tzinfo=None)

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        CHAVE,
    )

    with Session(engine) as db:
        db.add(
            SessaoVerificadaCliente(
                barbearia_slug=TENANT,
                telefone_cliente=TELEFONE,
                token_hash=servico.calcular_hash_sessao_cliente(
                    token=token,
                    tenant_slug=TENANT,
                    chave_secreta=CHAVE,
                ),
                criado_em=momento,
                expira_em=momento + timedelta(minutes=30),
            )
        )
        db.commit()

    resposta = client.get(
        url(telefone="5581999990002"),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code in (401, 403)



def test_sem_chave_otp_nao_autoriza_historico_http(
    ambiente_http,
    monkeypatch,
):
    from settings import get_settings

    client, _ = ambiente_http

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        None,
    )

    resposta = client.get(
        url(),
        headers={
            "Authorization": "Bearer token-ficticio-de-teste",
        },
    )

    assert resposta.status_code == 503
    assert "agendamentos" not in resposta.text.lower()
