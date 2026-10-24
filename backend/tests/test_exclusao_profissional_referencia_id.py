"""Regressao de exclusao com referencia ao profissional."""

from datetime import date, timedelta

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import models
from services.profissional_service import deletar_profissional


TENANT = "tenant-exclusao-id"


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def habilitar_fk(conn, _):
        cursor = conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    models.Base.metadata.create_all(
        engine,
        tables=[
            models.ServicoBarbearia.__table__,
            models.Profissional.__table__,
            models.ServicoProfissional.__table__,
            models.Agendamento.__table__,
        ],
    )

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


def _profissional(db):
    profissional = models.Profissional(
        barbearia_slug=TENANT,
        nome="Nome Atual",
        comissao_tipo="nenhuma",
        comissao_valor=0,
    )

    db.add(profissional)
    db.commit()
    return profissional.id


def _reserva(db, profissional_id, nome_historico):
    reserva = models.Agendamento(
        barbearia_slug=TENANT,
        cliente_nome="Cliente Teste",
        servico="Servico Teste",
        profissional=nome_historico,
        profissional_id=profissional_id,
        data=date.today() + timedelta(days=7),
        horario="10:00",
        status="confirmado",
        telefone_cliente="81999999999",
    )

    db.add(reserva)
    db.commit()
    return reserva.id


def test_reserva_nova_com_nome_diferente_bloqueia_exclusao(db):
    profissional_id = _profissional(db)

    reserva_id = _reserva(
        db,
        profissional_id,
        "Nome Antigo",
    )

    with pytest.raises(HTTPException) as captura:
        deletar_profissional(db, profissional_id, TENANT)

    assert captura.value.status_code == 409
    assert db.get(models.Profissional, profissional_id) is not None

    reserva = db.get(models.Agendamento, reserva_id)

    assert reserva is not None
    assert reserva.profissional_id == profissional_id
    assert reserva.profissional == "Nome Antigo"


def test_reserva_historica_sem_id_bloqueia_exclusao(db):
    profissional_id = _profissional(db)

    reserva_id = _reserva(
        db,
        None,
        "Nome Atual",
    )

    with pytest.raises(HTTPException) as captura:
        deletar_profissional(db, profissional_id, TENANT)

    assert captura.value.status_code == 409
    assert db.get(models.Profissional, profissional_id) is not None

    reserva = db.get(models.Agendamento, reserva_id)

    assert reserva is not None
    assert reserva.profissional_id is None
    assert reserva.profissional == "Nome Atual"



def test_id_de_outro_profissional_nao_bloqueia_exclusao(db):
    profissional_a_id = _profissional(db)

    profissional_b = models.Profissional(
        barbearia_slug=TENANT,
        nome="Outro Profissional",
        comissao_tipo="nenhuma",
        comissao_valor=0,
    )
    db.add(profissional_b)
    db.commit()

    profissional_b_id = profissional_b.id

    # O nome historico coincide com A, mas o ID pertence a B.
    reserva_id = _reserva(
        db,
        profissional_b_id,
        "Nome Atual",
    )

    resultado = deletar_profissional(
        db,
        profissional_a_id,
        TENANT,
    )

    assert resultado is True
    assert db.get(models.Profissional, profissional_a_id) is None
    assert db.get(models.Profissional, profissional_b_id) is not None

    reserva = db.get(models.Agendamento, reserva_id)

    assert reserva is not None
    assert reserva.barbearia_slug == TENANT
    assert reserva.profissional_id == profissional_b_id
    assert reserva.profissional == "Nome Atual"


def test_reserva_historica_continua_bloqueando_por_nome(db):
    profissional_a_id = _profissional(db)

    reserva_id = _reserva(
        db,
        None,
        "Nome Atual",
    )

    with pytest.raises(HTTPException) as captura:
        deletar_profissional(
            db,
            profissional_a_id,
            TENANT,
        )

    assert captura.value.status_code == 409

    assert db.get(
        models.Profissional,
        profissional_a_id,
    ) is not None

    reserva = db.get(models.Agendamento, reserva_id)

    assert reserva is not None
    assert reserva.profissional_id is None
    assert reserva.profissional == "Nome Atual"



def test_reserva_cancelada_com_id_permite_exclusao(db):
    profissional_id = _profissional(db)

    reserva_id = _reserva(
        db,
        profissional_id,
        "Nome Atual",
    )

    reserva = db.get(models.Agendamento, reserva_id)
    reserva.status = "cancelado"
    db.commit()

    resultado = deletar_profissional(
        db,
        profissional_id,
        TENANT,
    )

    assert resultado is True
    assert db.get(models.Profissional, profissional_id) is None

    reserva = db.get(models.Agendamento, reserva_id)

    assert reserva is not None
    assert reserva.profissional_id is None
    assert reserva.profissional == "Nome Atual"
    assert reserva.status == "cancelado"
    assert reserva.barbearia_slug == TENANT


def test_reserva_passada_com_id_permite_exclusao(db):
    profissional_id = _profissional(db)

    reserva_id = _reserva(
        db,
        profissional_id,
        "Nome Atual",
    )

    reserva = db.get(models.Agendamento, reserva_id)
    reserva.data = date.today() - timedelta(days=1)
    db.commit()

    resultado = deletar_profissional(
        db,
        profissional_id,
        TENANT,
    )

    assert resultado is True
    assert db.get(models.Profissional, profissional_id) is None

    reserva = db.get(models.Agendamento, reserva_id)

    assert reserva is not None
    assert reserva.profissional_id is None
    assert reserva.profissional == "Nome Atual"
    assert reserva.barbearia_slug == TENANT
