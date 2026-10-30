
"""Contratos HTTP da confirmacao OTP do cliente.

Somente SQLite em memoria. Nenhuma entrega WhatsApp real.
"""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from database import Base
from main import app
from models import DesafioVerificacaoCliente, SessaoVerificadaCliente
from services import cliente_verificacao_service as servico


TENANT = "tenant-otp-http"
TELEFONE = "5581999990001"
DESAFIO = "desafio-http-confirmacao-001"
CODIGO = "123456"
CHAVE = "segredo-exclusivo-teste-http-otp"


@pytest.fixture()
def ambiente_confirmacao(monkeypatch):
    from settings import get_settings

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)

    momento = datetime.now(UTC).replace(tzinfo=None)

    with Session(engine) as db:
        db.add(
            DesafioVerificacaoCliente(
                barbearia_slug=TENANT,
                telefone_cliente=TELEFONE,
                desafio_id=DESAFIO,
                codigo_hash=servico.calcular_hash_otp(
                    codigo=CODIGO,
                    tenant_slug=TENANT,
                    telefone=TELEFONE,
                    desafio_id=DESAFIO,
                    chave_secreta=CHAVE,
                ),
                criado_em=momento,
                expira_em=momento + timedelta(minutes=5),
                tentativas=0,
            )
        )
        db.commit()

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        CHAVE,
    )

    def banco_teste():
        with Session(engine) as db:
            yield db

    from routers import cliente_verificacao_router

    app.dependency_overrides[
        cliente_verificacao_router.get_db
    ] = banco_teste

    with TestClient(app) as client:
        yield client, engine

    app.dependency_overrides.pop(
        cliente_verificacao_router.get_db,
        None,
    )
    engine.dispose()


def confirmar(client, codigo=CODIGO, tenant=TENANT):
    return client.post(
        f"/api/{tenant}/cliente/verificacao/confirmar",
        json={
            "telefone": TELEFONE,
            "desafio_id": DESAFIO,
            "codigo": codigo,
        },
    )


def test_codigo_correto_gera_sessao_http(ambiente_confirmacao):
    client, engine = ambiente_confirmacao

    resposta = confirmar(client)

    assert resposta.status_code == 200
    token = resposta.json().get("token")
    assert isinstance(token, str) and token

    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()
        assert desafio.usado_em is not None
        assert db.query(SessaoVerificadaCliente).count() == 1


def test_codigo_incorreto_nao_gera_sessao_http(ambiente_confirmacao):
    client, engine = ambiente_confirmacao

    resposta = confirmar(client, codigo="999999")

    assert resposta.status_code in (400, 401, 422)

    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()
        assert desafio.tentativas == 1
        assert db.query(SessaoVerificadaCliente).count() == 0


def test_outro_tenant_nao_gera_sessao_http(ambiente_confirmacao):
    client, engine = ambiente_confirmacao

    resposta = confirmar(client, tenant="outro-tenant")

    assert resposta.status_code in (400, 401, 404, 422)

    with Session(engine) as db:
        assert db.query(SessaoVerificadaCliente).count() == 0


def test_desafio_consumido_nao_emite_outra_sessao_http(
    ambiente_confirmacao,
):
    client, engine = ambiente_confirmacao

    primeira = confirmar(client)
    segunda = confirmar(client)

    assert primeira.status_code == 200
    assert segunda.status_code in (400, 401, 422)

    with Session(engine) as db:
        assert db.query(SessaoVerificadaCliente).count() == 1



def test_falha_commit_nao_emite_token_http(
    ambiente_confirmacao,
):
    from unittest.mock import patch

    from sqlalchemy.orm import Session as SQLAlchemySession

    client, engine = ambiente_confirmacao

    commit_original = SQLAlchemySession.commit
    falhas_simuladas = []

    def commit_com_falha(self):
        falhas_simuladas.append(True)
        raise RuntimeError("falha simulada no commit OTP")

    # O fixture ja criou e confirmou o desafio antes deste patch.
    with patch.object(
        SQLAlchemySession,
        "commit",
        commit_com_falha,
    ):
        with pytest.raises(
            RuntimeError,
            match="falha simulada no commit OTP",
        ):
            confirmar(client)

    assert falhas_simuladas

    # Verificar persistencia em nova sessao, sem o patch.
    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()

        assert desafio.usado_em is None
        assert desafio.tentativas == 0
        assert db.query(SessaoVerificadaCliente).count() == 0



def test_token_confirmado_autoriza_historico_do_cliente(
    ambiente_confirmacao,
):
    from routers import agendamento_router

    client, engine = ambiente_confirmacao

    # Ambos os routers devem usar o mesmo SQLite isolado.
    def banco_agendamentos_teste():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[
        agendamento_router.get_db
    ] = banco_agendamentos_teste

    try:
        confirmacao = confirmar(client)

        assert confirmacao.status_code == 200

        token = confirmacao.json()["token"]

        assert isinstance(token, str)
        assert token

        cabecalhos = {
            "Authorization": f"Bearer {token}"
        }

        historico = client.get(
            f"/api/{TENANT}/agendamentos/publico",
            params={"telefone": TELEFONE},
            headers=cabecalhos,
        )

        assert historico.status_code == 200

        assert isinstance(
            historico.json(),
            dict,
        )

        outro_telefone = client.get(
            f"/api/{TENANT}/agendamentos/publico",
            params={
                "telefone": "5581999990002",
            },
            headers=cabecalhos,
        )

        assert outro_telefone.status_code in (401, 403)

        sem_token = client.get(
            f"/api/{TENANT}/agendamentos/publico",
            params={"telefone": TELEFONE},
        )

        assert sem_token.status_code in (401, 403)

    finally:
        app.dependency_overrides.pop(
            agendamento_router.get_db,
            None,
        )



def test_sem_chave_otp_nao_emite_sessao_http(
    ambiente_confirmacao,
    monkeypatch,
):
    from settings import get_settings

    client, engine = ambiente_confirmacao

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        None,
    )

    resposta = confirmar(client)

    assert resposta.status_code == 503
    assert "token" not in resposta.text.lower()

    with Session(engine) as db:
        desafio = db.query(DesafioVerificacaoCliente).one()

        assert desafio.usado_em is None
        assert desafio.tentativas == 0
        assert db.query(SessaoVerificadaCliente).count() == 0
