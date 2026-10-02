from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from routers import cliente_router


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

    models.InteracaoClienteCRM.__table__.create(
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
                    codigo_publico="crm-ana-1",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente Ana",
                    telefone_cliente="81911111111",
                    servico="Corte",
                    profissional="Ana",
                    data=date(2026, 9, 10),
                    horario="09:00",
                    valor=120,
                    status="concluido",
                ),
                models.Agendamento(
                    codigo_publico="crm-ana-2",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente Ana",
                    telefone_cliente="81911111111",
                    servico="Barba",
                    profissional="Ana",
                    data=date(2026, 9, 20),
                    horario="10:00",
                    valor=80,
                    status="concluido",
                ),
                models.Agendamento(
                    codigo_publico="crm-bruno",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente Bruno",
                    telefone_cliente="81922222222",
                    servico="Corte",
                    profissional="Bruno",
                    data=date(2026, 9, 15),
                    horario="11:00",
                    valor=50,
                    status="concluido",
                ),
                models.Agendamento(
                    codigo_publico="crm-outro",
                    barbearia_slug="tenant-b",
                    cliente_nome="Outro Tenant",
                    telefone_cliente="81933333333",
                    servico="Corte",
                    profissional="Ana",
                    data=date(2026, 9, 15),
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


def listar(
    db_session,
    contexto,
):
    return cliente_router.listar_clientes_admin(
        tenant_slug="tenant-a",
        busca=None,
        db=db_session,
        _tenant_autorizado="tenant-a",
        contexto=contexto,
    )


def detalhe(
    db_session,
    contexto,
):
    return cliente_router.obter_cliente_admin(
        tenant_slug="tenant-a",
        telefone="81911111111",
        db=db_session,
        _tenant_autorizado="tenant-a",
        contexto=contexto,
    )


def test_gestor_recebe_financeiro_crm(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    assert resposta[
        "faturamento_total_concluido"
    ] == 250

    assert resposta[
        "ticket_medio_geral"
    ] == pytest.approx(
        250 / 3
    )

    cliente_ana = next(
        cliente
        for cliente in resposta["clientes"]
        if cliente["telefone"]
        == "81911111111"
    )

    assert cliente_ana[
        "faturamento_total_concluido"
    ] == 200

    assert cliente_ana[
        "ticket_medio"
    ] == 100


def test_recepcao_nao_recebe_financeiro_crm(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "recepcao",
            "permissoes": [
                "ver_clientes",
            ],
        },
    )

    assert resposta[
        "total_clientes"
    ] == 2

    assert resposta[
        "faturamento_total_concluido"
    ] is None

    assert resposta[
        "ticket_medio_geral"
    ] is None

    assert all(
        cliente[
            "faturamento_total_concluido"
        ] is None
        for cliente
        in resposta["clientes"]
    )

    assert all(
        cliente["ticket_medio"]
        is None
        for cliente
        in resposta["clientes"]
    )


def test_recepcao_com_financeiro_geral_recebe_valores(
    db_session,
):
    resposta = listar(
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
    ] == 250


def test_sem_permissao_clientes_recebe_403_lista(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        listar(
            db_session,
            {
                "papel": "prestador",
                "permissoes": [
                    (
                        "ver_clientes_dos_"
                        "proprios_atendimentos"
                    ),
                ],
            },
        )

    assert erro.value.status_code == 403


def test_gestor_recebe_valor_no_historico(
    db_session,
):
    resposta = detalhe(
        db_session,
        {
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    assert resposta["total"] == 2

    assert sorted(
        item["valor"]
        for item
        in resposta["agendamentos"]
    ) == [
        80,
        120,
    ]


def test_recepcao_nao_recebe_valor_no_historico(
    db_session,
):
    resposta = detalhe(
        db_session,
        {
            "papel": "recepcao",
            "permissoes": [
                "ver_clientes",
            ],
        },
    )

    assert resposta["total"] == 2

    assert all(
        item["valor"] is None
        for item
        in resposta["agendamentos"]
    )


def test_sem_permissao_clientes_recebe_403_detalhe(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        detalhe(
            db_session,
            {
                "papel": "prestador",
                "permissoes": [
                    (
                        "ver_clientes_dos_"
                        "proprios_atendimentos"
                    ),
                ],
            },
        )

    assert erro.value.status_code == 403


def test_isolamento_tenant_na_lista(
    db_session,
):
    resposta = listar(
        db_session,
        {
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    telefones = {
        cliente["telefone"]
        for cliente
        in resposta["clientes"]
    }

    assert "81933333333" not in telefones

    assert resposta[
        "faturamento_total_concluido"
    ] == 250
