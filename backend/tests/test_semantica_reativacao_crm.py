from datetime import date, datetime, timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import models
from database import Base
from routers import cliente_router


def criar_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
    )

    Base.metadata.create_all(bind=engine)

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    return engine, Session()


def contexto_gestor():
    return {
        "papel": "gestor",
        "permissoes": ["*"],
    }


def criar_agendamento(
    db,
    *,
    codigo,
    telefone,
    data_agendamento,
    criado_em,
):
    agendamento = models.Agendamento(
        codigo_publico=codigo,
        barbearia_slug="tenant-a",
        cliente_nome="Cliente CRM",
        telefone_cliente=telefone,
        servico="Corte",
        profissional="Ana",
        data=data_agendamento,
        horario="10:00",
        valor=100,
        status="confirmado",
        criado_em=criado_em,
    )

    db.add(agendamento)
    db.commit()

    # Quando criado_em=None, o default Python do modelo
    # e aplicado durante o INSERT. Para representar um
    # agendamento realmente legado da migration, persistimos
    # NULL explicitamente depois da insercao.
    if criado_em is None:
        agendamento.criado_em = None
        db.commit()
        db.refresh(agendamento)

    return agendamento


def obter_cliente(db, telefone):
    resposta = cliente_router.listar_clientes_admin(
        tenant_slug="tenant-a",
        busca=None,
        db=db,
        _tenant_autorizado="tenant-a",
        contexto=contexto_gestor(),
    )

    return next(
        cliente
        for cliente in resposta["clientes"]
        if cliente["telefone"] == telefone
    )


def test_crm_expoe_criacao_mais_recente_de_agendamento_futuro():
    engine, db = criar_db()

    try:
        hoje = date.today()

        criar_agendamento(
            db,
            codigo="futuro-antigo",
            telefone="81999999999",
            data_agendamento=hoje + timedelta(days=2),
            criado_em=datetime(2026, 9, 1, 10, 0),
        )

        criar_agendamento(
            db,
            codigo="futuro-novo",
            telefone="81999999999",
            data_agendamento=hoje + timedelta(days=10),
            criado_em=datetime(2026, 10, 2, 15, 30),
        )

        cliente = obter_cliente(
            db,
            "81999999999",
        )

        assert cliente["proximo_agendamento"] == (
            hoje + timedelta(days=2)
        ).isoformat()

        assert (
            cliente[
                "ultimo_agendamento_futuro_criado_em"
            ]
            == "2026-10-02T15:30:00"
        )

    finally:
        db.close()
        engine.dispose()


def test_crm_legado_null_nao_inventa_evidencia_de_criacao():
    engine, db = criar_db()

    try:
        hoje = date.today()

        criar_agendamento(
            db,
            codigo="futuro-legado",
            telefone="81988888888",
            data_agendamento=hoje + timedelta(days=5),
            criado_em=None,
        )

        cliente = obter_cliente(
            db,
            "81988888888",
        )

        assert cliente["proximo_agendamento"] == (
            hoje + timedelta(days=5)
        ).isoformat()

        assert (
            cliente[
                "ultimo_agendamento_futuro_criado_em"
            ]
            is None
        )

    finally:
        db.close()
        engine.dispose()
