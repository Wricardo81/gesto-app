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
                    codigo_publico="hist-a1",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente A",
                    telefone_cliente="81911111111",
                    servico="Corte",
                    profissional="Ana",
                    data=date(2026, 9, 10),
                    horario="09:00",
                    valor=120,
                    status="concluido",
                ),
                models.Agendamento(
                    codigo_publico="hist-a2",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente A",
                    telefone_cliente="81911111111",
                    servico="Barba",
                    profissional="Bruno",
                    data=date(2026, 9, 20),
                    horario="10:00",
                    valor=80,
                    status="concluido",
                ),
                models.Agendamento(
                    codigo_publico="hist-a3",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente A",
                    telefone_cliente="81911111111",
                    servico="Corte",
                    profissional="Ana",
                    data=date(2026, 9, 25),
                    horario="11:00",
                    valor=50,
                    status="cancelado",
                ),
                models.Agendamento(
                    codigo_publico="hist-b",
                    barbearia_slug="tenant-b",
                    cliente_nome="Outro Tenant",
                    telefone_cliente="81911111111",
                    servico="Corte",
                    profissional="Ana",
                    data=date(2026, 9, 30),
                    horario="12:00",
                    valor=999,
                    status="concluido",
                ),
            ]
        )

        db.commit()

        yield db

    finally:
        db.close()
        engine.dispose()


def obter(
    db_session,
    contexto,
):
    return (
        agendamento_router
        .obter_historico_cliente_admin(
            tenant_slug="tenant-a",
            telefone="81911111111",
            db=db_session,
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto,
        )
    )


def test_gestor_recebe_historico_com_financeiro(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    assert resposta[
        "total_agendamentos"
    ] == 3

    assert resposta[
        "total_cancelamentos"
    ] == 1

    assert resposta[
        "faturamento_total_concluido"
    ] == 200

    assert sorted(
        item["valor"]
        for item
        in resposta["agendamentos"]
    ) == [
        50,
        80,
        120,
    ]


def test_recepcao_nao_recebe_financeiro(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "recepcao",
            "permissoes": [
                "ver_clientes",
            ],
        },
    )

    assert resposta[
        "total_agendamentos"
    ] == 3

    assert resposta[
        "faturamento_total_concluido"
    ] is None

    assert all(
        item["valor"] is None
        for item
        in resposta["agendamentos"]
    )


def test_recepcao_com_financeiro_geral(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "recepcao",
            "permissoes": [
                "ver_clientes",
                "ver_financeiro_geral",
            ],
        },
    )

    assert resposta[
        "faturamento_total_concluido"
    ] == 200


def test_prestador_ve_apenas_proprios_atendimentos(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome": "Ana",
            "permissoes": [
                (
                    "ver_clientes_dos_"
                    "proprios_atendimentos"
                ),
                "ver_financeiro_proprio",
            ],
        },
    )

    assert resposta[
        "total_agendamentos"
    ] == 2

    assert resposta[
        "total_cancelamentos"
    ] == 1

    assert all(
        item["profissional"] == "Ana"
        for item
        in resposta["agendamentos"]
    )

    assert resposta[
        "faturamento_total_concluido"
    ] == 120


def test_prestador_sem_financeiro_nao_recebe_valores(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome": "Ana",
            "permissoes": [
                (
                    "ver_clientes_dos_"
                    "proprios_atendimentos"
                ),
            ],
        },
    )

    assert resposta[
        "faturamento_total_concluido"
    ] is None

    assert all(
        item["valor"] is None
        for item
        in resposta["agendamentos"]
    )


def test_prestador_sem_vinculo_retorna_vazio(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome": "",
            "permissoes": [
                (
                    "ver_clientes_dos_"
                    "proprios_atendimentos"
                ),
            ],
        },
    )

    assert resposta[
        "total_agendamentos"
    ] == 0

    assert resposta[
        "agendamentos"
    ] == []


def test_sem_permissao_clientes_recebe_403(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        obter(
            db_session,
            {
                "papel": "recepcao",
                "permissoes": [],
            },
        )

    assert erro.value.status_code == 403


def test_isolamento_tenant(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    valores = [
        item["valor"]
        for item
        in resposta["agendamentos"]
    ]

    assert 999 not in valores
