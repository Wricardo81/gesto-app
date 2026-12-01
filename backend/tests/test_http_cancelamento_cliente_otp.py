"""Regressao da autorizacao OTP no cancelamento publico."""

from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from main import app
from database import Base
from models import Agendamento
from routers import agendamento_router


TENANT = "tenant-cancelamento-otp"
TELEFONE = "5581999990001"
CODIGO = "codigo-publico-exclusivo-teste-289"


@pytest.fixture()
def ambiente_cancelamento():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        db.add(
            Agendamento(
                barbearia_slug=TENANT,
                codigo_publico=CODIGO,
                telefone_cliente=TELEFONE,
                cliente_nome="Cliente Teste OTP",
                servico="Servico Teste",
                profissional="Profissional Teste",
                data=date.today() + timedelta(days=30),
                horario="10:00",
                valor=50.0,
                status="confirmado",
            )
        )
        db.commit()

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
            agendamento_router.get_db,
            None,
        )
        engine.dispose()


def test_cancelamento_sem_token_otp_deve_ser_bloqueado(
    ambiente_cancelamento,
):
    client, engine = ambiente_cancelamento

    resposta = client.put(
        (
            f"/api/{TENANT}/agendamentos/publico/"
            f"{CODIGO}/cancelar"
        ),
        json={
            "telefone_cliente": TELEFONE,
            "motivo_cancelamento": "Teste de seguranca",
        },
    )

    with Session(engine) as db:
        agendamento = (
            db.query(Agendamento)
            .filter(
                Agendamento.codigo_publico == CODIGO,
            )
            .one()
        )

        status_final = agendamento.status

    assert resposta.status_code == 401, (
        "Cancelamento sem OTP deveria retornar HTTP 401. "
        f"Recebido: HTTP {resposta.status_code}. "
        f"Status persistido: {status_final}."
    )

    assert status_final == "confirmado"



def _criar_sessao_cancelamento(
    engine,
    *,
    tenant=TENANT,
    telefone=TELEFONE,
    expirada=False,
    revogada=False,
):
    from datetime import UTC, datetime
    from models import SessaoVerificadaCliente
    from services import cliente_verificacao_service as servico

    chave = "segredo-exclusivo-teste-cancelamento-291"
    token = servico.gerar_token_sessao_cliente()
    agora = datetime.now(UTC).replace(tzinfo=None)

    with Session(engine) as db:
        db.add(
            SessaoVerificadaCliente(
                barbearia_slug=tenant,
                telefone_cliente=telefone,
                token_hash=servico.calcular_hash_sessao_cliente(
                    token=token,
                    tenant_slug=tenant,
                    chave_secreta=chave,
                ),
                criado_em=agora - timedelta(minutes=5),
                expira_em=(
                    agora - timedelta(minutes=1)
                    if expirada
                    else agora + timedelta(minutes=30)
                ),
                revogado_em=agora if revogada else None,
            )
        )
        db.commit()

    return token, chave


def _consultar_status_cancelamento(engine):
    with Session(engine) as db:
        return (
            db.query(Agendamento)
            .filter(Agendamento.codigo_publico == CODIGO)
            .one()
            .status
        )


def _solicitar_cancelamento(client, token=None):
    headers = (
        {"Authorization": f"Bearer {token}"}
        if token is not None
        else {}
    )

    return client.put(
        f"/api/{TENANT}/agendamentos/publico/{CODIGO}/cancelar",
        json={
            "telefone_cliente": TELEFONE,
            "motivo_cancelamento": "Teste OTP",
        },
        headers=headers,
    )


def test_cancelamento_token_invalido(
    ambiente_cancelamento,
    monkeypatch,
):
    from settings import get_settings

    client, engine = ambiente_cancelamento

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        "segredo-exclusivo-teste-cancelamento-291",
    )

    resposta = _solicitar_cancelamento(
        client,
        "token-inventado",
    )

    assert resposta.status_code == 401
    assert _consultar_status_cancelamento(engine) == "confirmado"


@pytest.mark.parametrize(
    "cenario",
    [
        "expirada",
        "revogada",
        "outro_tenant",
        "outro_telefone",
    ],
)
def test_cancelamento_rejeita_sessao_fora_do_escopo(
    ambiente_cancelamento,
    monkeypatch,
    cenario,
):
    from settings import get_settings

    client, engine = ambiente_cancelamento

    token, chave = _criar_sessao_cancelamento(
        engine,
        tenant=(
            "outro-tenant"
            if cenario == "outro_tenant"
            else TENANT
        ),
        telefone=(
            "5581999990002"
            if cenario == "outro_telefone"
            else TELEFONE
        ),
        expirada=cenario == "expirada",
        revogada=cenario == "revogada",
    )

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        chave,
    )

    resposta = _solicitar_cancelamento(client, token)

    assert resposta.status_code == 401
    assert _consultar_status_cancelamento(engine) == "confirmado"


def test_cancelamento_sessao_valida(
    ambiente_cancelamento,
    monkeypatch,
):
    from settings import get_settings

    client, engine = ambiente_cancelamento

    token, chave = _criar_sessao_cancelamento(engine)

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        chave,
    )

    resposta = _solicitar_cancelamento(client, token)

    assert resposta.status_code == 200, resposta.text
    assert _consultar_status_cancelamento(engine) == "cancelado"


def test_credencial_individual_consulta_nao_cancela(
    ambiente_cancelamento,
    monkeypatch,
):
    """Credencial de consulta nao substitui sessao OTP."""
    from settings import get_settings
    from services.acesso_individual_cliente_service import (
        gerar_credencial_acesso_individual,
        validar_credencial_acesso_individual,
    )

    client, engine = ambiente_cancelamento

    chave_individual = (
        "segredo-isolado-credencial-individual-teste-686"
    )
    chave_otp = (
        "segredo-isolado-sessao-otp-teste-686-abc123"
    )

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        chave_otp,
    )

    credencial = gerar_credencial_acesso_individual(
        tenant_slug=TENANT,
        codigo_publico=CODIGO,
        chave_secreta=chave_individual,
    )

    # Primeiro provar que a credencial de consulta e valida.
    assert validar_credencial_acesso_individual(
        credencial=credencial,
        tenant_slug=TENANT,
        codigo_publico=CODIGO,
        chave_secreta=chave_individual,
    )

    assert (
        _consultar_status_cancelamento(engine)
        == "confirmado"
    )

    resposta = client.put(
        f"/api/{TENANT}/agendamentos/publico/{CODIGO}/cancelar",
        headers={
            "Authorization": f"Bearer {credencial}",
        },
        json={
            "telefone_cliente": TELEFONE,
            "motivo_cancelamento": "Teste de isolamento",
        },
    )

    # Contrato HTTP: consulta individual nao e sessao OTP.
    assert resposta.status_code == 401, resposta.text

    # A tentativa indevida nao pode modificar a reserva.
    assert (
        _consultar_status_cancelamento(engine)
        == "confirmado"
    )
