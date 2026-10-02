from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from routers import agendamento_router


@pytest.fixture
def db_session():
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

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    db = Session()

    try:
        db.add_all(
            [
                models.Agendamento(
                    codigo_publico=
                        "agenda-ana",
                    barbearia_slug=
                        "tenant-a",
                    cliente_nome=
                        "Cliente Ana",
                    telefone_cliente=
                        "81911111111",
                    servico="Corte",
                    profissional="Ana",
                    data=date(
                        2026,
                        10,
                        10,
                    ),
                    horario="09:00",
                    valor=120,
                    status="confirmado",
                ),
                models.Agendamento(
                    codigo_publico=
                        "agenda-bruno",
                    barbearia_slug=
                        "tenant-a",
                    cliente_nome=
                        "Cliente Bruno",
                    telefone_cliente=
                        "81922222222",
                    servico="Barba",
                    profissional="Bruno",
                    data=date(
                        2026,
                        10,
                        10,
                    ),
                    horario="10:00",
                    valor=80,
                    status="confirmado",
                ),
                models.Agendamento(
                    codigo_publico=
                        "agenda-tenant-b",
                    barbearia_slug=
                        "tenant-b",
                    cliente_nome=
                        "Outro Tenant",
                    telefone_cliente=
                        "81933333333",
                    servico="Corte",
                    profissional="Ana",
                    data=date(
                        2026,
                        10,
                        10,
                    ),
                    horario="11:00",
                    valor=999,
                    status="confirmado",
                ),
            ]
        )

        db.commit()

        yield db

    finally:
        db.close()
        engine.dispose()


def listar(
    db_session,
    contexto,
):
    return (
        agendamento_router
        .listar_agendamentos_admin(
            tenant_slug="tenant-a",
            data_inicio=None,
            data_fim=None,
            db=db_session,
            _tenant_autorizado=
                "tenant-a",
            contexto_usuario=contexto,
        )
    )


def test_gestor_recebe_valores(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    assert (
        resposta["total_agendamentos"]
        == 2
    )

    assert (
        resposta["faturamento_previsto"]
        == 200
    )

    assert sorted(
        item["valor"]
        for item
        in resposta["agendamentos"]
    ) == [
        80,
        120,
    ]


def test_recepcao_nao_recebe_valores(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "recepcao",
            "permissoes": [
                "ver_agenda_geral",
            ],
        },
    )

    assert (
        resposta["total_agendamentos"]
        == 2
    )

    assert (
        resposta["faturamento_previsto"]
        is None
    )

    assert all(
        item["valor"] is None
        for item
        in resposta["agendamentos"]
    )


def test_recepcao_com_financeiro_geral_recebe_valores(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "recepcao",
            "permissoes": [
                "ver_agenda_geral",
                "ver_financeiro_geral",
            ],
        },
    )

    assert (
        resposta["faturamento_previsto"]
        == 200
    )

    assert sorted(
        item["valor"]
        for item
        in resposta["agendamentos"]
    ) == [
        80,
        120,
    ]


def test_prestador_com_financeiro_proprio(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome":
                "Ana",
            "permissoes": [
                "ver_agenda_propria",
                "ver_financeiro_proprio",
            ],
        },
    )

    assert (
        resposta["total_agendamentos"]
        == 1
    )

    assert (
        resposta["faturamento_previsto"]
        == 120
    )

    agendamento = (
        resposta["agendamentos"][0]
    )

    assert (
        agendamento["profissional"]
        == "Ana"
    )

    assert (
        agendamento["valor"]
        == 120
    )


def test_prestador_sem_financeiro_nao_recebe_valor(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome":
                "Ana",
            "permissoes": [
                "ver_agenda_propria",
            ],
        },
    )

    assert (
        resposta["total_agendamentos"]
        == 1
    )

    assert (
        resposta["faturamento_previsto"]
        is None
    )

    assert (
        resposta["agendamentos"][0]
        ["valor"]
        is None
    )


def test_sem_permissao_de_agenda_rejeita(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        listar(
            db_session,
            {
                "papel": "recepcao",
                "permissoes": [],
            },
        )

    assert (
        erro.value.status_code
        == 403
    )


def test_prestador_sem_vinculo_retorna_vazio(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome": "",
            "permissoes": [
                "ver_agenda_propria",
                "ver_financeiro_proprio",
            ],
        },
    )

    assert resposta == {
        "total_agendamentos": 0,
        "faturamento_previsto": 0,
        "agendamentos": [],
    }
