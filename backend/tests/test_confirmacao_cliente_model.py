from datetime import (
    UTC,
    date,
    datetime,
)

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models


def criar_session():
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

    return engine, Session


def montar_agendamento(
    *,
    codigo_publico: str,
):
    return models.Agendamento(
        codigo_publico=codigo_publico,
        barbearia_slug="tenant-a",
        cliente_nome="Cliente Teste",
        telefone_cliente="81999999999",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 10, 7),
        horario="10:00",
        valor=50,
        status="confirmado",
    )


def test_confirmacao_cliente_inicia_vazia():
    engine, Session = criar_session()
    db = Session()

    try:
        agendamento = montar_agendamento(
            codigo_publico="confirmacao-vazia",
        )

        db.add(agendamento)
        db.commit()
        db.refresh(agendamento)

        assert agendamento.status == "confirmado"
        assert agendamento.confirmado_cliente_em is None
        assert agendamento.confirmacao_cliente_origem is None

    finally:
        db.close()
        engine.dispose()


def test_persiste_confirmacao_ativa_sem_alterar_status():
    engine, Session = criar_session()
    db = Session()

    try:
        momento = datetime(
            2026,
            10,
            6,
            17,
            30,
            tzinfo=UTC,
        ).replace(
            tzinfo=None
        )

        agendamento = montar_agendamento(
            codigo_publico="confirmacao-publica",
        )

        agendamento.confirmado_cliente_em = momento
        agendamento.confirmacao_cliente_origem = "publico"

        db.add(agendamento)
        db.commit()
        db.refresh(agendamento)

        assert agendamento.status == "confirmado"
        assert agendamento.confirmado_cliente_em == momento
        assert (
            agendamento.confirmacao_cliente_origem
            == "publico"
        )

    finally:
        db.close()
        engine.dispose()
