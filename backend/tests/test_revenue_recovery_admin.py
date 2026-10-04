from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
import models
from routers import agendamento_router


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
    )

    Base.metadata.create_all(
        bind=engine
    )

    Session = sessionmaker(
        bind=engine
    )

    db = Session()

    try:
        yield db

    finally:
        db.close()
        engine.dispose()


def criar_origem(
    db,
    *,
    tenant="tenant-a",
    status="cancelado",
):
    agendamento = models.Agendamento(
        codigo_publico=(
            f"origem-{tenant}-{status}"
        ),
        barbearia_slug=tenant,
        cliente_nome="Cliente Recovery",
        telefone_cliente="81999999999",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 9, 20),
        horario="10:00",
        valor=80,
        status=status,
        aceita_lembrete_whatsapp=True,
        aceita_promocoes_whatsapp=False,
    )

    db.add(agendamento)
    db.commit()
    db.refresh(agendamento)

    return agendamento


@pytest.mark.parametrize(
    "status_origem",
    [
        "cancelado",
        "faltou",
    ],
)
def test_recovery_cria_novo_agendamento(
    db_session,
    monkeypatch,
    status_origem,
):
    origem = criar_origem(
        db_session,
        status=status_origem,
    )

    recebido = {}

    def criar_fake(
        db,
        tenant_slug,
        dados,
        agendamento_origem_id=None,
    ):
        recebido["tenant_slug"] = (
            tenant_slug
        )
        recebido["cliente_nome"] = (
            dados.cliente_nome
        )
        recebido["telefone"] = (
            dados.telefone_cliente
        )
        recebido["servico"] = (
            dados.servico
        )
        recebido["profissional"] = (
            dados.profissional
        )
        recebido["data"] = dados.data
        recebido["horario"] = (
            dados.horario
        )
        recebido["agendamento_origem_id"] = (
            agendamento_origem_id
        )

        return {
            "id": 9001,
            "status": "confirmado",
            "data": dados.data,
            "horario": dados.horario,
        }

    monkeypatch.setattr(
        agendamento_router
        .agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    resposta = (
        agendamento_router
        .criar_agendamento_revenue_recovery_admin(
            tenant_slug="tenant-a",
            agendamento_id=origem.id,
            dados=(
                agendamento_router
                .CriarAgendamentoRevenueRecoveryAdmin(
                    data="2026-09-25",
                    horario="14:30",
                )
            ),
            db=db_session,
            _tenant_autorizado="tenant-a",
            contexto_usuario={
                "papel": "recepcao",
                "permissoes": [
                    "criar_agendamento",
                ],
            },
        )
    )

    assert (
        resposta["origem"]["id"]
        == origem.id
    )

    assert (
        resposta["origem"]["status"]
        == status_origem
    )

    assert (
        resposta["agendamento"]["status"]
        == "confirmado"
    )

    assert recebido == {
        "tenant_slug": "tenant-a",
        "cliente_nome":
            "Cliente Recovery",
        "telefone":
            "81999999999",
        "servico":
            "Corte",
        "profissional":
            "Ana",
        "data":
            "2026-09-25",
        "horario":
            "14:30",
        "agendamento_origem_id":
            origem.id,
    }

    db_session.refresh(origem)

    assert origem.status == status_origem
    assert origem.data == date(
        2026,
        9,
        20,
    )
    assert origem.horario == "10:00"


def test_recovery_exige_permissao_criar(
    db_session,
    monkeypatch,
):
    origem = criar_origem(
        db_session
    )

    chamado = {
        "executado": False,
    }

    def criar_fake(*args, **kwargs):
        chamado["executado"] = True
        return {}

    monkeypatch.setattr(
        agendamento_router
        .agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .criar_agendamento_revenue_recovery_admin(
                tenant_slug="tenant-a",
                agendamento_id=origem.id,
                dados=(
                    agendamento_router
                    .CriarAgendamentoRevenueRecoveryAdmin(
                        data="2026-09-25",
                        horario="14:30",
                    )
                ),
                db=db_session,
                _tenant_autorizado=
                    "tenant-a",
                contexto_usuario={
                    "papel": "prestador",
                    "permissoes": [
                        "ver_agenda_propria",
                    ],
                },
            )
        )

    assert erro.value.status_code == 403
    assert chamado["executado"] is False


def test_recovery_rejeita_status_ativo(
    db_session,
    monkeypatch,
):
    origem = criar_origem(
        db_session,
        status="confirmado",
    )

    chamado = {
        "executado": False,
    }

    def criar_fake(*args, **kwargs):
        chamado["executado"] = True
        return {}

    monkeypatch.setattr(
        agendamento_router
        .agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .criar_agendamento_revenue_recovery_admin(
                tenant_slug="tenant-a",
                agendamento_id=origem.id,
                dados=(
                    agendamento_router
                    .CriarAgendamentoRevenueRecoveryAdmin(
                        data="2026-09-25",
                        horario="14:30",
                    )
                ),
                db=db_session,
                _tenant_autorizado=
                    "tenant-a",
                contexto_usuario={
                    "papel": "gestor",
                    "permissoes": ["*"],
                },
            )
        )

    assert erro.value.status_code == 409
    assert chamado["executado"] is False


def test_recovery_rejeita_outro_tenant(
    db_session,
    monkeypatch,
):
    origem = criar_origem(
        db_session,
        tenant="tenant-b",
    )

    chamado = {
        "executado": False,
    }

    def criar_fake(*args, **kwargs):
        chamado["executado"] = True
        return {}

    monkeypatch.setattr(
        agendamento_router
        .agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .criar_agendamento_revenue_recovery_admin(
                tenant_slug="tenant-a",
                agendamento_id=origem.id,
                dados=(
                    agendamento_router
                    .CriarAgendamentoRevenueRecoveryAdmin(
                        data="2026-09-25",
                        horario="14:30",
                    )
                ),
                db=db_session,
                _tenant_autorizado=
                    "tenant-a",
                contexto_usuario={
                    "papel": "gestor",
                    "permissoes": ["*"],
                },
            )
        )

    assert erro.value.status_code == 404
    assert chamado["executado"] is False


def test_recovery_rejeita_mesmo_slot(
    db_session,
    monkeypatch,
):
    origem = criar_origem(
        db_session
    )

    chamado = {
        "executado": False,
    }

    def criar_fake(*args, **kwargs):
        chamado["executado"] = True
        return {}

    monkeypatch.setattr(
        agendamento_router
        .agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .criar_agendamento_revenue_recovery_admin(
                tenant_slug="tenant-a",
                agendamento_id=origem.id,
                dados=(
                    agendamento_router
                    .CriarAgendamentoRevenueRecoveryAdmin(
                        data="2026-09-20",
                        horario="10:00",
                    )
                ),
                db=db_session,
                _tenant_autorizado=
                    "tenant-a",
                contexto_usuario={
                    "papel": "gestor",
                    "permissoes": ["*"],
                },
            )
        )

    assert erro.value.status_code == 409
    assert chamado["executado"] is False


def test_recovery_rejeita_origem_ja_recuperada(
    db_session,
    monkeypatch,
):
    origem = criar_origem(
        db_session,
        status="cancelado",
    )

    recovery = models.Agendamento(
        codigo_publico="recovery-existente",
        barbearia_slug="tenant-a",
        cliente_nome="Cliente Recovery",
        telefone_cliente="81999999999",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 9, 25),
        horario="14:30",
        valor=80,
        status="confirmado",
        agendamento_origem_id=origem.id,
    )

    db_session.add(recovery)
    db_session.commit()

    chamado = {
        "executado": False,
    }

    def criar_fake(*args, **kwargs):
        chamado["executado"] = True
        return {}

    monkeypatch.setattr(
        agendamento_router
        .agendamento_service,
        "criar_novo_agendamento",
        criar_fake,
    )

    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .criar_agendamento_revenue_recovery_admin(
                tenant_slug="tenant-a",
                agendamento_id=origem.id,
                dados=(
                    agendamento_router
                    .CriarAgendamentoRevenueRecoveryAdmin(
                        data="2026-09-26",
                        horario="15:00",
                    )
                ),
                db=db_session,
                _tenant_autorizado="tenant-a",
                contexto_usuario={
                    "papel": "gestor",
                    "permissoes": ["*"],
                },
            )
        )

    assert erro.value.status_code == 409
    assert chamado["executado"] is False


def test_agendamento_origem_id_e_unico(
    db_session,
):
    from sqlalchemy.exc import IntegrityError

    origem = criar_origem(
        db_session,
        status="faltou",
    )

    primeiro = models.Agendamento(
        codigo_publico="recovery-unique-1",
        barbearia_slug="tenant-a",
        cliente_nome="Cliente Recovery",
        telefone_cliente="81999999999",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 9, 25),
        horario="14:30",
        valor=80,
        status="confirmado",
        agendamento_origem_id=origem.id,
    )

    segundo = models.Agendamento(
        codigo_publico="recovery-unique-2",
        barbearia_slug="tenant-a",
        cliente_nome="Cliente Recovery",
        telefone_cliente="81999999999",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 9, 26),
        horario="15:00",
        valor=80,
        status="confirmado",
        agendamento_origem_id=origem.id,
    )

    db_session.add(primeiro)
    db_session.commit()

    db_session.add(segundo)

    with pytest.raises(IntegrityError):
        db_session.commit()

    db_session.rollback()


def test_rota_recovery_admin_registrada():
    encontrada = False

    for rota in (
        agendamento_router.router.routes
    ):
        if (
            getattr(rota, "path", "")
            == (
                "/api/{tenant_slug}/admin/"
                "revenue-recovery/"
                "{agendamento_id}/agendar"
            )
            and "POST"
            in getattr(
                rota,
                "methods",
                set(),
            )
        ):
            encontrada = True
            break

    assert encontrada is True


def test_horarios_recovery_resolve_duracao_no_backend(
    db_session,
    monkeypatch,
):
    origem = criar_origem(
        db_session,
        status="cancelado",
    )

    servico = models.ServicoBarbearia(
        barbearia_slug="tenant-a",
        nome="Corte",
        preco=80,
        duracao=45,
    )

    db_session.add(servico)
    db_session.commit()

    recebido = {}

    def horarios_fake(
        db,
        tenant_slug,
        data_agendamento,
        duracao_minutos,
        profissional_nome,
    ):
        recebido["tenant_slug"] = (
            tenant_slug
        )
        recebido["data"] = (
            data_agendamento
        )
        recebido["duracao"] = (
            duracao_minutos
        )
        recebido["profissional"] = (
            profissional_nome
        )

        return {
            "horarios_disponiveis": [
                "09:00",
                "09:45",
            ],
        }

    monkeypatch.setattr(
        agendamento_router
        .agendamento_service,
        "obter_horarios_disponiveis",
        horarios_fake,
    )

    resposta = (
        agendamento_router
        .listar_horarios_revenue_recovery_admin(
            tenant_slug="tenant-a",
            agendamento_id=origem.id,
            data="2026-09-25",
            db=db_session,
            _tenant_autorizado="tenant-a",
            contexto_usuario={
                "papel": "recepcao",
                "permissoes": [
                    "criar_agendamento",
                ],
            },
        )
    )

    assert resposta[
        "duracao_minutos"
    ] == 45

    assert resposta[
        "horarios_disponiveis"
    ] == [
        "09:00",
        "09:45",
    ]

    assert recebido == {
        "tenant_slug": "tenant-a",
        "data": "2026-09-25",
        "duracao": 45,
        "profissional": "Ana",
    }


def test_horarios_recovery_exige_servico_atual(
    db_session,
):
    origem = criar_origem(
        db_session,
        status="faltou",
    )

    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .listar_horarios_revenue_recovery_admin(
                tenant_slug="tenant-a",
                agendamento_id=origem.id,
                data="2026-09-25",
                db=db_session,
                _tenant_autorizado=
                    "tenant-a",
                contexto_usuario={
                    "papel": "gestor",
                    "permissoes": ["*"],
                },
            )
        )

    assert erro.value.status_code == 404


def test_rota_horarios_recovery_registrada():
    encontrada = False

    for rota in (
        agendamento_router.router.routes
    ):
        if (
            getattr(rota, "path", "")
            == (
                "/api/{tenant_slug}/admin/"
                "revenue-recovery/"
                "{agendamento_id}/horarios"
            )
            and "GET"
            in getattr(
                rota,
                "methods",
                set(),
            )
        ):
            encontrada = True
            break

    assert encontrada is True
