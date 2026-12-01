"""Testes do modelo de vinculo com FKs SQLite ativas."""

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    Agendamento,
    VinculoContaAgendamento,
)


def agora():
    return datetime.now(timezone.utc).replace(
        tzinfo=None
    )


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def ativar_fks(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Dependencias do modelo Agendamento.
    # Tabelas auxiliares locais, sem dados de producao.
    with engine.begin() as conexao:
        conexao.exec_driver_sql(
            "CREATE TABLE profissionais "
            "(id INTEGER PRIMARY KEY)"
        )
        conexao.exec_driver_sql(
            "CREATE TABLE servicos "
            "(id INTEGER PRIMARY KEY)"
        )

    for tabela in (
        ContaClienteFinal.__table__,
        Agendamento.__table__,
        VinculoContaAgendamento.__table__,
    ):
        tabela.create(bind=engine)

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


def criar_conta(db, email="cliente@example.com"):
    momento = agora()

    conta = ContaClienteFinal(
        nome="Cliente Teste",
        email=email,
        senha_hash="hash-simulado",
        ativo=True,
        email_confirmado_em=momento,
        criado_em=momento,
        atualizado_em=momento,
    )

    db.add(conta)
    db.commit()
    db.refresh(conta)
    return conta


def criar_agendamento(db, tenant, codigo):
    reserva = Agendamento(
        barbearia_slug=tenant,
        codigo_publico=codigo,
        cliente_nome="Cliente Teste",
        telefone_cliente="81999999999",
        servico="Corte",
        data=date(2026, 12, 10),
        horario="14:00",
        status="confirmado",
    )

    db.add(reserva)
    db.commit()
    db.refresh(reserva)
    return reserva


def vincular(db, conta_id, agendamento_id):
    vinculo = VinculoContaAgendamento(
        conta_cliente_id=conta_id,
        agendamento_id=agendamento_id,
        origem_comprovacao="credencial_individual",
        vinculado_em=agora(),
    )

    db.add(vinculo)
    db.commit()
    db.refresh(vinculo)
    return vinculo


def test_vinculo_persistido(db):
    conta = criar_conta(db)
    reserva = criar_agendamento(
        db, "salao-a", "RESERVA-A"
    )

    vinculo = vincular(db, conta.id, reserva.id)

    assert vinculo.id is not None
    assert vinculo.conta_cliente_id == conta.id
    assert vinculo.agendamento_id == reserva.id
    assert vinculo.origem_comprovacao == (
        "credencial_individual"
    )


def test_conta_pode_ter_reservas_em_dois_tenants(db):
    conta = criar_conta(db)

    reserva_a = criar_agendamento(
        db, "salao-a", "RESERVA-A"
    )
    reserva_b = criar_agendamento(
        db, "barbearia-b", "RESERVA-B"
    )

    vincular(db, conta.id, reserva_a.id)
    vincular(db, conta.id, reserva_b.id)

    assert (
        db.query(VinculoContaAgendamento)
        .filter_by(conta_cliente_id=conta.id)
        .count()
        == 2
    )


def test_reserva_nao_pode_pertencer_a_duas_contas(db):
    primeira = criar_conta(
        db, "primeira@example.com"
    )
    segunda = criar_conta(
        db, "segunda@example.com"
    )
    reserva = criar_agendamento(
        db, "salao-a", "RESERVA-UNICA"
    )

    vincular(db, primeira.id, reserva.id)

    with pytest.raises(IntegrityError):
        vincular(db, segunda.id, reserva.id)


def test_vinculo_rejeita_conta_inexistente(db):
    reserva = criar_agendamento(
        db, "salao-a", "RESERVA-A"
    )

    with pytest.raises(IntegrityError):
        vincular(db, 999999, reserva.id)


def test_vinculo_rejeita_reserva_inexistente(db):
    conta = criar_conta(db)

    with pytest.raises(IntegrityError):
        vincular(db, conta.id, 999999)


def test_vinculo_nao_armazenar_credencial(db):
    conta = criar_conta(db)
    reserva = criar_agendamento(
        db, "salao-a", "RESERVA-A"
    )

    vinculo = vincular(db, conta.id, reserva.id)

    colunas = set(
        VinculoContaAgendamento.__table__.columns.keys()
    )

    assert "token" not in colunas
    assert "credencial" not in colunas
    assert "senha_hash" not in colunas
    assert vinculo.vinculado_em is not None


def test_dependencias_sqlite_estao_disponiveis(db):
    conexao = db.connection()

    profissionais = conexao.exec_driver_sql(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name='profissionais'"
    ).scalar()

    servicos = conexao.exec_driver_sql(
        "SELECT name FROM sqlite_master "
        "WHERE type='table' AND name='servicos'"
    ).scalar()

    fks = conexao.exec_driver_sql(
        "PRAGMA foreign_keys"
    ).scalar()

    assert profissionais == "profissionais"
    assert servicos == "servicos"
    assert fks == 1
