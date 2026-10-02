from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from routers import agenda_router


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    for tabela in [
        models.ConfiguracaoAgenda.__table__,
        models.ServicoBarbearia.__table__,
        models.Profissional.__table__,
        models.Agendamento.__table__,
        models.BloqueioAgenda.__table__,
    ]:
        tabela.create(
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
                models.Profissional(
                    barbearia_slug="tenant-a",
                    nome="Ana",
                ),
                models.Profissional(
                    barbearia_slug="tenant-a",
                    nome="Bruno",
                ),
                models.Agendamento(
                    codigo_publico="visual-ana",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente Ana",
                    telefone_cliente="81911111111",
                    servico="Corte",
                    profissional="Ana",
                    data=date(2026, 10, 10),
                    horario="09:00",
                    valor=120,
                    status="confirmado",
                ),
                models.Agendamento(
                    codigo_publico="visual-bruno",
                    barbearia_slug="tenant-a",
                    cliente_nome="Cliente Bruno",
                    telefone_cliente="81922222222",
                    servico="Barba",
                    profissional="Bruno",
                    data=date(2026, 10, 10),
                    horario="10:00",
                    valor=80,
                    status="concluido",
                ),
                models.Agendamento(
                    codigo_publico="visual-outro",
                    barbearia_slug="tenant-b",
                    cliente_nome="Outro Tenant",
                    telefone_cliente="81933333333",
                    servico="Corte",
                    profissional="Ana",
                    data=date(2026, 10, 10),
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


def obter(
    db_session,
    contexto,
    profissional=None,
):
    return (
        agenda_router
        .obter_agenda_diaria_admin(
            tenant_slug="tenant-a",
            data="2026-10-10",
            profissional=profissional,
            db=db_session,
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto,
        )
    )


def test_gestor_recebe_financeiro(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    assert (
        resposta["resumo"]
        ["faturamento_previsto"]
        == 120
    )

    assert (
        resposta["resumo"]
        ["faturamento_concluido"]
        == 80
    )

    valores = sorted(
        item["valor"]
        for item
        in resposta["agendamentos"]
    )

    assert valores == [80, 120]


def test_recepcao_nao_recebe_financeiro(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "recepcao",
            "permissoes": [
                "ver_agenda_geral",
            ],
        },
    )

    assert (
        resposta["resumo"]
        ["faturamento_previsto"]
        is None
    )

    assert (
        resposta["resumo"]
        ["faturamento_concluido"]
        is None
    )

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
                "ver_agenda_geral",
                "ver_financeiro_geral",
            ],
        },
    )

    assert (
        resposta["resumo"]
        ["faturamento_previsto"]
        == 120
    )


def test_prestador_recebe_apenas_propria_agenda(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome": "Ana",
            "permissoes": [
                "ver_agenda_propria",
                "ver_financeiro_proprio",
            ],
        },
        profissional="Bruno",
    )

    assert len(
        resposta["agendamentos"]
    ) == 1

    assert (
        resposta["agendamentos"][0]
        ["profissional"]
        == "Ana"
    )

    assert (
        resposta["agendamentos"][0]
        ["valor"]
        == 120
    )

    assert [
        item["nome"]
        for item
        in resposta["profissionais"]
    ] == ["Ana"]


def test_prestador_sem_financeiro_nao_recebe_valor(
    db_session,
):
    resposta = obter(
        db_session,
        {
            "papel": "prestador",
            "profissional_nome": "Ana",
            "permissoes": [
                "ver_agenda_propria",
            ],
        },
    )

    assert (
        resposta["agendamentos"][0]
        ["valor"]
        is None
    )

    assert (
        resposta["resumo"]
        ["faturamento_previsto"]
        is None
    )


def test_sem_permissao_recebe_403(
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

    clientes = {
        item["cliente_nome"]
        for item
        in resposta["agendamentos"]
    }

    assert "Outro Tenant" not in clientes
