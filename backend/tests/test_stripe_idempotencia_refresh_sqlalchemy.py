from sqlalchemy import create_engine
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

import models


def consultar_evento(db, event_id):
    return (
        db.query(models.EventoStripeRecebido)
        .filter(
            models.EventoStripeRecebido.stripe_event_id
            == event_id
        )
        .with_for_update()
        .populate_existing()
        .first()
    )


def test_releitura_reflete_processamento_de_outra_sessao(
    tmp_path,
):
    # SQLite temporario testa o refresh do ORM.
    # Nao reproduz bloqueios FOR UPDATE do PostgreSQL.
    banco = tmp_path / "idempotencia_teste.db"
    engine = create_engine(
        f"sqlite+pysqlite:///{banco.as_posix()}"
    )

    models.EventoStripeRecebido.__table__.create(bind=engine)

    try:
        with Session(
            engine,
            expire_on_commit=False,
        ) as preparacao:
            preparacao.add(
                models.EventoStripeRecebido(
                    stripe_event_id="evt_refresh_teste",
                    tipo_evento="customer.subscription.created",
                    status="adiado",
                )
            )
            preparacao.commit()

        with (
            Session(engine, expire_on_commit=False) as sessao_a,
            Session(engine, expire_on_commit=False) as sessao_b,
        ):
            evento_a = (
                sessao_a.query(models.EventoStripeRecebido)
                .filter_by(
                    stripe_event_id="evt_refresh_teste"
                )
                .one()
            )

            assert evento_a.status == "adiado"

            evento_b = (
                sessao_b.query(models.EventoStripeRecebido)
                .filter_by(
                    stripe_event_id="evt_refresh_teste"
                )
                .one()
            )

            evento_b.status = "processado"
            sessao_b.commit()

            # Sessao A ainda tem o objeto antigo em memoria.
            assert evento_a.status == "adiado"

            recarregado = consultar_evento(
                sessao_a, "evt_refresh_teste"
            )

            assert recarregado is evento_a
            assert recarregado.status == "processado"

            # Uma reentrega nao deve finalizar novamente
            # um evento ja processado.
            assert recarregado.status != "adiado"
            sessao_a.rollback()

    finally:
        engine.dispose()


def test_consulta_gera_for_update_para_postgresql():
    consulta = (
        models.EventoStripeRecebido.__table__
        .select()
        .where(
            models.EventoStripeRecebido.stripe_event_id
            == "evt_sql_teste"
        )
        .with_for_update()
    )

    sql = str(
        consulta.compile(
            dialect=postgresql.dialect()
        )
    ).upper()

    assert "FOR UPDATE" in sql

    # Compilacao local: nenhuma conexao PostgreSQL.
