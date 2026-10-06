from datetime import date, datetime

import pytest

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models


@pytest.fixture()
def db():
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

    models.AvaliacaoAtendimento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    session = Session()

    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def criar_agendamento_concluido(
    db,
    *,
    id=1001,
    tenant="tenant-a",
):
    agendamento = models.Agendamento(
        id=id,
        codigo_publico=f"avaliacao-{tenant}-{id}",
        barbearia_slug=tenant,
        cliente_nome="Cliente Teste",
        telefone_cliente="81999999999",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 10, 6),
        horario="10:00",
        valor=50,
        status="concluido",
    )

    db.add(agendamento)
    db.commit()
    db.refresh(agendamento)

    return agendamento


def test_cria_avaliacao_de_atendimento_concluido(
    db,
):
    agendamento = criar_agendamento_concluido(
        db
    )

    avaliacao = models.AvaliacaoAtendimento(
        barbearia_slug="tenant-a",
        agendamento_id=agendamento.id,
        nota=5,
        comentario="Atendimento excelente.",
    )

    db.add(avaliacao)
    db.commit()
    db.refresh(avaliacao)

    assert avaliacao.id is not None
    assert avaliacao.barbearia_slug == "tenant-a"
    assert avaliacao.agendamento_id == agendamento.id
    assert avaliacao.nota == 5
    assert avaliacao.comentario == (
        "Atendimento excelente."
    )
    assert isinstance(
        avaliacao.criado_em,
        datetime,
    )


def test_comentario_e_opcional(
    db,
):
    agendamento = criar_agendamento_concluido(
        db
    )

    avaliacao = models.AvaliacaoAtendimento(
        barbearia_slug="tenant-a",
        agendamento_id=agendamento.id,
        nota=4,
    )

    db.add(avaliacao)
    db.commit()
    db.refresh(avaliacao)

    assert avaliacao.comentario is None


def test_nao_permite_duas_avaliacoes_do_mesmo_atendimento(
    db,
):
    agendamento = criar_agendamento_concluido(
        db
    )

    primeira = models.AvaliacaoAtendimento(
        barbearia_slug="tenant-a",
        agendamento_id=agendamento.id,
        nota=5,
    )

    db.add(primeira)
    db.commit()

    duplicada = models.AvaliacaoAtendimento(
        barbearia_slug="tenant-a",
        agendamento_id=agendamento.id,
        nota=4,
    )

    db.add(duplicada)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()

    quantidade = (
        db.query(models.AvaliacaoAtendimento)
        .filter(
            models.AvaliacaoAtendimento.barbearia_slug
            == "tenant-a",

            models.AvaliacaoAtendimento.agendamento_id
            == agendamento.id,
        )
        .count()
    )

    assert quantidade == 1


@pytest.mark.parametrize(
    "nota",
    [
        0,
        6,
    ],
)
def test_banco_rejeita_nota_fora_de_1_a_5(
    db,
    nota,
):
    agendamento = criar_agendamento_concluido(
        db,
        id=2000 + nota,
    )

    avaliacao = models.AvaliacaoAtendimento(
        barbearia_slug="tenant-a",
        agendamento_id=agendamento.id,
        nota=nota,
    )

    db.add(avaliacao)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_permite_mesmo_id_logico_em_tenants_diferentes(
    db,
):
    primeiro = criar_agendamento_concluido(
        db,
        id=3001,
        tenant="tenant-a",
    )

    segundo = criar_agendamento_concluido(
        db,
        id=3002,
        tenant="tenant-b",
    )

    db.add_all([
        models.AvaliacaoAtendimento(
            barbearia_slug="tenant-a",
            agendamento_id=primeiro.id,
            nota=5,
        ),
        models.AvaliacaoAtendimento(
            barbearia_slug="tenant-b",
            agendamento_id=segundo.id,
            nota=4,
        ),
    ])

    db.commit()

    assert (
        db.query(models.AvaliacaoAtendimento)
        .count()
        == 2
    )
