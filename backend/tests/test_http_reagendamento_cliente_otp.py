from datetime import date, timedelta, datetime

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from main import app

from routers import agendamento_router

from services import agendamento_service





@pytest.fixture()
def ambiente_booking_publico(
    monkeypatch,
):
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    tabelas = [
        models.Barbearia.__table__,
        models.ConfiguracaoAgenda.__table__,
        models.ServicoBarbearia.__table__,
        models.Profissional.__table__,
        models.ServicoProfissional.__table__,
        models.Agendamento.__table__,
        models.BloqueioAgenda.__table__,
        models.OutboxPush.__table__,
    ]

    for tabela in tabelas:
        tabela.create(
            bind=engine,
            checkfirst=True,
        )

    models.AvaliacaoAtendimento.__table__.create(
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

    # O objetivo desta suite e congelar o contrato
    # de disponibilidade/agendamento, nao testar
    # novamente billing/acesso do tenant.
    monkeypatch.setattr(
        agendamento_router,
        "validar_empresa_pode_operar",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        agendamento_service,
        "validar_acesso_operacional_tenant",
        lambda *args, **kwargs: None,
    )

    monkeypatch.setattr(
        agendamento_service.push_notification_service,
        "notificar_novo_agendamento_admin",
        lambda **kwargs: {
            "enviadas": 0,
            "falhas": 0,
            "desativadas": 0,
        },
    )

    monkeypatch.setattr(
        agendamento_router.push_notification_service,
        "notificar_cancelamento_agendamento_admin",
        lambda **kwargs: {
            "enviadas": 0,
            "falhas": 0,
            "desativadas": 0,
        },
    )

    monkeypatch.setattr(
        agendamento_router.push_notification_service,
        "notificar_reagendamento_agendamento_admin",
        lambda **kwargs: {
            "enviadas": 0,
            "falhas": 0,
            "desativadas": 0,
        },
    )

    client = TestClient(app)

    data_alvo = (
        date.today()
        + timedelta(days=10)
    )

    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Booking",
            slug="tenant-booking",
            plano_ativo=True,
            status_assinatura="active",
            status_pagamento="em_dia",
        )

        config = models.ConfiguracaoAgenda(
            barbearia_slug="tenant-booking",
            hora_abertura=9,
            hora_fechamento=12,
        )

        servico = models.ServicoBarbearia(
            barbearia_slug="tenant-booking",
            nome="Corte",
            preco=50,
            duracao=30,
        )

        profissional = models.Profissional(
            barbearia_slug="tenant-booking",
            nome="Ana",
        )

        db.add_all([
            empresa,
            config,
            servico,
            profissional,
        ])

        db.flush()

        vinculo = models.ServicoProfissional(
            barbearia_slug="tenant-booking",
            servico_id=servico.id,
            profissional_id=profissional.id,
        )

        db.add(vinculo)

        db.commit()

    finally:
        db.close()

    try:
        yield {
            "client": client,
            "Session": Session,
            "data": data_alvo,
        }

    finally:
        app.dependency_overrides.pop(
            agendamento_router.get_db,
            None,
        )



def criar_agendamento_para_reagendamento(
    Session,
    data_alvo,
    *,
    horario="09:00",
    telefone="81999999999",
    status="confirmado",
    confirmado_cliente_em=None,
):
    db = Session()

    try:
        agendamento = models.Agendamento(
            codigo_publico="codigo-reagendamento",
            barbearia_slug="tenant-booking",
            cliente_nome="Cliente Booking",
            servico="Corte",
            profissional="Ana",
            data=data_alvo,
            horario=horario,
            valor=50,
            telefone_cliente=telefone,
            status=status,
            confirmado_cliente_em=confirmado_cliente_em,
            confirmacao_cliente_origem=(
                "publico"
                if confirmado_cliente_em
                else None
            ),
        )

        db.add(
            agendamento
        )

        db.commit()
        db.refresh(
            agendamento
        )

        return {
            "id":
                agendamento.id,

            "codigo_publico":
                agendamento.codigo_publico,
        }

    finally:
        db.close()



def payload_reagendamento(
    data_alvo,
    horario,
    telefone="81999999999",
):
    return {
        "telefone_cliente":
            telefone,

        "data":
            data_alvo.isoformat(),

        "horario":
            horario,
    }



def url_reagendamento(
    codigo_publico,
):
    return (
        "/api/tenant-booking/"
        "agendamentos/publico/"
        f"{codigo_publico}/reagendar"
    )






@pytest.fixture(autouse=True)
def preparar_tabela_sessoes_otp_reagendamento(
    ambiente_booking_publico,
):
    """Cria somente a tabela OTP no SQLite isolado da fixture."""

    Session = ambiente_booking_publico["Session"]

    with Session() as db:
        bind = db.get_bind()

        assert bind.dialect.name == "sqlite", (
            "Este teste exige banco SQLite isolado."
        )

        models.SessaoVerificadaCliente.__table__.create(
            bind=bind,
            checkfirst=True,
        )

        assert (
            models.SessaoVerificadaCliente.__table__.exists(bind)
            if hasattr(
                models.SessaoVerificadaCliente.__table__,
                "exists",
            )
            else True
        )


def test_reagendamento_sem_otp_nao_altera_agendamento(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    original = criar_agendamento_para_reagendamento(
        Session,
        data_alvo,
        horario="09:00",
    )

    nova_data = data_alvo + timedelta(days=1)

    resposta = client.put(
        url_reagendamento(original["codigo_publico"]),
        json=payload_reagendamento(nova_data, "10:00"),
    )

    db = Session()

    try:
        agendamento = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id == original["id"]
            )
            .one()
        )

        data_persistida = agendamento.data
        horario_persistido = agendamento.horario
    finally:
        db.close()

    assert resposta.status_code == 401, (
        "Reagendamento sem OTP deveria retornar HTTP 401. "
        f"Recebido: HTTP {resposta.status_code}. "
        f"Data persistida: {data_persistida}. "
        f"Horario persistido: {horario_persistido}."
    )

    assert data_persistida == data_alvo
    assert horario_persistido == "09:00"



def _criar_sessao_reagendamento_otp(
    Session,
    *,
    tenant="tenant-booking",
    telefone="81999999999",
    expirada=False,
    revogada=False,
):
    from datetime import UTC, datetime
    from models import SessaoVerificadaCliente
    from services import cliente_verificacao_service as servico

    chave = "segredo-isolado-reagendamento-299"
    token = servico.gerar_token_sessao_cliente()
    agora = datetime.now(UTC).replace(tzinfo=None)

    with Session() as db:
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


def _estado_reagendamento_otp(Session, agendamento_id):
    with Session() as db:
        agendamento = (
            db.query(models.Agendamento)
            .filter(models.Agendamento.id == agendamento_id)
            .one()
        )

        return agendamento.data, agendamento.horario


def _preparar_reagendamento_otp(ambiente):
    Session = ambiente["Session"]
    data_alvo = ambiente["data"]

    original = criar_agendamento_para_reagendamento(
        Session,
        data_alvo,
        horario="09:00",
    )

    return original, data_alvo


def test_reagendamento_token_inventado_otp(
    ambiente_booking_publico,
    monkeypatch,
):
    from settings import get_settings

    ambiente = ambiente_booking_publico
    client = ambiente["client"]
    Session = ambiente["Session"]

    original, data_alvo = _preparar_reagendamento_otp(ambiente)

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        "segredo-isolado-reagendamento-299",
    )

    resposta = client.put(
        url_reagendamento(original["codigo_publico"]),
        json=payload_reagendamento(
            data_alvo + timedelta(days=1),
            "10:00",
        ),
        headers={
            "Authorization": "Bearer token-inventado",
        },
    )

    assert resposta.status_code == 401
    assert _estado_reagendamento_otp(
        Session, original["id"]
    ) == (data_alvo, "09:00")


@pytest.mark.parametrize(
    "cenario",
    [
        "expirada",
        "revogada",
        "outro_tenant",
        "outro_telefone",
    ],
)
def test_reagendamento_rejeita_sessao_fora_do_escopo_otp(
    ambiente_booking_publico,
    monkeypatch,
    cenario,
):
    from settings import get_settings

    ambiente = ambiente_booking_publico
    client = ambiente["client"]
    Session = ambiente["Session"]

    original, data_alvo = _preparar_reagendamento_otp(ambiente)

    token, chave = _criar_sessao_reagendamento_otp(
        Session,
        tenant=(
            "tenant-externo"
            if cenario == "outro_tenant"
            else "tenant-booking"
        ),
        telefone=(
            "81988888888"
            if cenario == "outro_telefone"
            else "81999999999"
        ),
        expirada=cenario == "expirada",
        revogada=cenario == "revogada",
    )

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        chave,
    )

    resposta = client.put(
        url_reagendamento(original["codigo_publico"]),
        json=payload_reagendamento(
            data_alvo + timedelta(days=1),
            "10:00",
        ),
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert resposta.status_code == 401
    assert _estado_reagendamento_otp(
        Session, original["id"]
    ) == (data_alvo, "09:00")


def test_reagendamento_sessao_valida_otp(
    ambiente_booking_publico,
    monkeypatch,
):
    from settings import get_settings

    ambiente = ambiente_booking_publico
    client = ambiente["client"]
    Session = ambiente["Session"]

    original, data_alvo = _preparar_reagendamento_otp(ambiente)

    token, chave = _criar_sessao_reagendamento_otp(Session)

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        chave,
    )

    nova_data = data_alvo + timedelta(days=1)

    resposta = client.put(
        url_reagendamento(original["codigo_publico"]),
        json=payload_reagendamento(nova_data, "10:00"),
        headers={
            "Authorization": f"Bearer {token}",
        },
    )

    assert resposta.status_code == 200, resposta.text

    assert _estado_reagendamento_otp(
        Session, original["id"]
    ) == (nova_data, "10:00")
