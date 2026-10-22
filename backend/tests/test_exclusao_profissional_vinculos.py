import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import models
from services.profissional_service import deletar_profissional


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

    with Session(engine) as sessao:
        yield sessao

    engine.dispose()


def criar_dados(db):
    servico_a = models.ServicoBarbearia(
        barbearia_slug="tenant-a",
        nome="Corte A",
        preco=50,
        duracao=30,
    )

    servico_b = models.ServicoBarbearia(
        barbearia_slug="tenant-b",
        nome="Corte B",
        preco=60,
        duracao=30,
    )

    profissional_a = models.Profissional(
        barbearia_slug="tenant-a",
        nome="Profissional A",
        comissao_tipo="nenhuma",
        comissao_valor=0,
    )

    profissional_b = models.Profissional(
        barbearia_slug="tenant-b",
        nome="Profissional B",
        comissao_tipo="nenhuma",
        comissao_valor=0,
    )

    db.add_all([
        servico_a,
        servico_b,
        profissional_a,
        profissional_b,
    ])
    db.flush()

    db.add_all([
        models.ServicoProfissional(
            barbearia_slug="tenant-a",
            servico_id=servico_a.id,
            profissional_id=profissional_a.id,
        ),
        models.ServicoProfissional(
            barbearia_slug="tenant-b",
            servico_id=servico_b.id,
            profissional_id=profissional_b.id,
        ),
    ])

    db.commit()

    return profissional_a.id, profissional_b.id


def criar_agendamento(db, tenant, profissional, data, status):
    reserva = models.Agendamento(
        barbearia_slug=tenant,
        cliente_nome="Cliente Teste",
        servico="Servico Teste",
        profissional=profissional,
        data=data,
        horario="10:00",
        status=status,
        telefone_cliente="81999999999",
    )

    db.add(reserva)
    db.commit()
    return reserva.id


def test_nao_exclui_profissional_com_reserva_futura(db):
    from datetime import date, timedelta
    from fastapi import HTTPException

    id_a, id_b = criar_dados(db)

    criar_agendamento(
        db,
        "tenant-a",
        "Profissional A",
        date.today() + timedelta(days=7),
        "confirmado",
    )

    with pytest.raises(HTTPException) as captura:
        deletar_profissional(db, id_a, "tenant-a")

    assert captura.value.status_code == 409
    assert db.get(models.Profissional, id_a) is not None

    assert (
        db.query(models.ServicoProfissional)
        .filter_by(barbearia_slug="tenant-a")
        .count()
        == 1
    )


def test_reserva_de_hoje_tambem_impede_exclusao(db):
    from datetime import date
    from fastapi import HTTPException

    id_a, _ = criar_dados(db)

    criar_agendamento(
        db,
        "tenant-a",
        "Profissional A",
        date.today(),
        "confirmado",
    )

    with pytest.raises(HTTPException) as captura:
        deletar_profissional(db, id_a, "tenant-a")

    assert captura.value.status_code == 409


def test_reserva_cancelada_nao_impede_exclusao(db):
    from datetime import date, timedelta

    id_a, _ = criar_dados(db)

    reserva_id = criar_agendamento(
        db,
        "tenant-a",
        "Profissional A",
        date.today() + timedelta(days=7),
        "cancelado",
    )

    assert deletar_profissional(db, id_a, "tenant-a") is True

    # Historico permanece intacto.
    assert db.get(models.Agendamento, reserva_id) is not None


def test_reserva_passada_nao_impede_exclusao(db):
    from datetime import date, timedelta

    id_a, _ = criar_dados(db)

    reserva_id = criar_agendamento(
        db,
        "tenant-a",
        "Profissional A",
        date.today() - timedelta(days=2),
        "confirmado",
    )

    assert deletar_profissional(db, id_a, "tenant-a") is True
    assert db.get(models.Agendamento, reserva_id) is not None


def test_reserva_de_outro_tenant_nao_impede_exclusao(db):
    from datetime import date, timedelta

    id_a, _ = criar_dados(db)

    criar_agendamento(
        db,
        "tenant-b",
        "Profissional A",
        date.today() + timedelta(days=7),
        "confirmado",
    )

    assert deletar_profissional(db, id_a, "tenant-a") is True


def test_excluir_profissional_remove_apenas_seus_vinculos(db):
    id_a, id_b = criar_dados(db)

    resultado = deletar_profissional(db, id_a, "tenant-a")

    assert resultado is True

    assert db.get(models.Profissional, id_a) is None
    assert db.get(models.Profissional, id_b) is not None

    assert (
        db.query(models.ServicoProfissional)
        .filter_by(barbearia_slug="tenant-a")
        .count()
        == 0
    )

    assert (
        db.query(models.ServicoProfissional)
        .filter_by(barbearia_slug="tenant-b")
        .count()
        == 1
    )

    assert db.query(models.ServicoBarbearia).count() == 2


def test_tenant_nao_pode_excluir_profissional_alheio(db):
    id_a, id_b = criar_dados(db)

    resultado = deletar_profissional(db, id_b, "tenant-a")

    assert resultado is False

    assert db.get(models.Profissional, id_a) is not None
    assert db.get(models.Profissional, id_b) is not None
    assert db.query(models.ServicoProfissional).count() == 2


def test_profissional_inexistente_nao_modifica_vinculos(db):
    criar_dados(db)

    resultado = deletar_profissional(
        db,
        999999,
        "tenant-a",
    )

    assert resultado is False
    assert db.query(models.Profissional).count() == 2
    assert db.query(models.ServicoProfissional).count() == 2
