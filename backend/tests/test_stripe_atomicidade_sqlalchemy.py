import pytest

from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    insert,
    select,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import EventoStripeRecebido


@pytest.fixture
def ambiente():
    engine = create_engine("sqlite+pysqlite:///:memory:")

    metadata = MetaData()

    financeiro = Table(
        "financeiro_simulado",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("status_pagamento", String(30), nullable=False),
    )

    metadata.create_all(engine)
    EventoStripeRecebido.__table__.create(bind=engine)

    with engine.begin() as conexao:
        conexao.execute(
            insert(financeiro).values(
                id=1,
                status_pagamento="pendente",
            )
        )

    try:
        yield engine, financeiro
    finally:
        engine.dispose()


def consultar_estado(db, financeiro):
    return db.execute(
        select(financeiro.c.status_pagamento)
        .where(financeiro.c.id == 1)
    ).scalar_one()


def registrar_evento(db, identificador):
    db.add(
        EventoStripeRecebido(
            stripe_event_id=identificador,
            tipo_evento="invoice.paid",
            status="processado",
        )
    )


def test_financeiro_e_evento_confirmados_juntos(ambiente):
    engine, financeiro = ambiente

    with Session(engine) as db:
        with db.begin():
            db.execute(
                update(financeiro)
                .where(financeiro.c.id == 1)
                .values(status_pagamento="em_dia")
            )
            registrar_evento(db, "evt_atomicidade_001")

    with Session(engine) as db:
        assert consultar_estado(db, financeiro) == "em_dia"
        assert db.query(EventoStripeRecebido).count() == 1


def test_erro_apos_atualizacao_desfaz_tudo(ambiente):
    engine, financeiro = ambiente

    with Session(engine) as db:
        with pytest.raises(
            RuntimeError,
            match="Falha simulada",
        ):
            with db.begin():
                db.execute(
                    update(financeiro)
                    .where(financeiro.c.id == 1)
                    .values(status_pagamento="em_dia")
                )
                registrar_evento(db, "evt_atomicidade_002")
                db.flush()
                raise RuntimeError("Falha simulada")

    with Session(engine) as db:
        assert consultar_estado(db, financeiro) == "pendente"
        assert db.query(EventoStripeRecebido).count() == 0


def test_duplicidade_desfaz_alteracao_financeira(ambiente):
    engine, financeiro = ambiente

    with Session(engine) as db:
        with db.begin():
            registrar_evento(db, "evt_atomicidade_003")

    with Session(engine) as db:
        with pytest.raises(IntegrityError):
            with db.begin():
                db.execute(
                    update(financeiro)
                    .where(financeiro.c.id == 1)
                    .values(status_pagamento="em_dia")
                )
                registrar_evento(db, "evt_atomicidade_003")
                db.flush()

    with Session(engine) as db:
        assert consultar_estado(db, financeiro) == "pendente"
        assert db.query(EventoStripeRecebido).count() == 1


def test_nova_transacao_apos_rollback(ambiente):
    engine, financeiro = ambiente

    with Session(engine) as db:
        with pytest.raises(RuntimeError):
            with db.begin():
                registrar_evento(db, "evt_descartado")
                db.flush()
                raise RuntimeError("Falha simulada")

        with db.begin():
            db.execute(
                update(financeiro)
                .where(financeiro.c.id == 1)
                .values(status_pagamento="em_dia")
            )
            registrar_evento(db, "evt_recuperado")

    with Session(engine) as db:
        assert consultar_estado(db, financeiro) == "em_dia"
        eventos = db.query(EventoStripeRecebido).all()
        assert len(eventos) == 1
        assert eventos[0].stripe_event_id == "evt_recuperado"
