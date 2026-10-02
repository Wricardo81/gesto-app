from datetime import date, datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import models
from database import Base


def criar_sessao():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={
            "check_same_thread": False,
        },
    )

    Base.metadata.create_all(bind=engine)

    Sessao = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
    )

    return engine, Sessao()


def test_novo_agendamento_recebe_criado_em_automaticamente():
    engine, db = criar_sessao()

    try:
        agendamento = models.Agendamento(
            codigo_publico="teste-criado-em",
            barbearia_slug="tenant-teste",
            cliente_nome="Cliente Teste",
            servico="Corte",
            horario="10:00",
            data=date(2026, 10, 10),
            valor=50,
            profissional="Ana",
            telefone_cliente="81999999999",
            status="confirmado",
        )

        db.add(agendamento)
        db.commit()
        db.refresh(agendamento)

        assert agendamento.criado_em is not None
        assert isinstance(
            agendamento.criado_em,
            datetime,
        )

    finally:
        db.close()
        engine.dispose()


def test_criado_em_permanece_nullable_para_legado():
    coluna = (
        models.Agendamento
        .__table__
        .c
        .criado_em
    )

    assert coluna.nullable is True
    assert coluna.default is not None
