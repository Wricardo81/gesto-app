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

    models.RecuperacaoAvaliacao.__table__.create(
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


def criar_avaliacao_negativa(
    db,
    *,
    tenant="tenant-a",
    agendamento_id=1001,
    nota=2,
):
    agendamento = models.Agendamento(
        id=agendamento_id,
        codigo_publico=(
            f"recuperacao-{tenant}-{agendamento_id}"
        ),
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
    db.flush()

    avaliacao = models.AvaliacaoAtendimento(
        barbearia_slug=tenant,
        agendamento_id=agendamento.id,
        nota=nota,
        comentario="Experiencia ruim.",
    )

    db.add(avaliacao)
    db.commit()
    db.refresh(avaliacao)

    return avaliacao


def test_cria_recuperacao_pendente_por_padrao(
    db,
):
    avaliacao = criar_avaliacao_negativa(db)

    recuperacao = models.RecuperacaoAvaliacao(
        barbearia_slug="tenant-a",
        avaliacao_id=avaliacao.id,
    )

    db.add(recuperacao)
    db.commit()
    db.refresh(recuperacao)

    assert recuperacao.id is not None
    assert recuperacao.status == "pendente"
    assert recuperacao.iniciado_em is None
    assert recuperacao.concluido_em is None
    assert isinstance(
        recuperacao.criado_em,
        datetime,
    )
    assert isinstance(
        recuperacao.atualizado_em,
        datetime,
    )


@pytest.mark.parametrize(
    "status",
    [
        "pendente",
        "em_contato",
        "recuperado",
        "nao_recuperado",
    ],
)
def test_aceita_status_validos(
    db,
    status,
):
    avaliacao = criar_avaliacao_negativa(
        db,
        agendamento_id={
            "pendente": 2001,
            "em_contato": 2002,
            "recuperado": 2003,
            "nao_recuperado": 2004,
        }[status],
    )

    recuperacao = models.RecuperacaoAvaliacao(
        barbearia_slug="tenant-a",
        avaliacao_id=avaliacao.id,
        status=status,
    )

    db.add(recuperacao)
    db.commit()

    assert recuperacao.status == status


def test_rejeita_status_invalido(
    db,
):
    avaliacao = criar_avaliacao_negativa(db)

    recuperacao = models.RecuperacaoAvaliacao(
        barbearia_slug="tenant-a",
        avaliacao_id=avaliacao.id,
        status="resolvido_magicamente",
    )

    db.add(recuperacao)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()


def test_nao_permite_duas_recuperacoes_da_mesma_avaliacao(
    db,
):
    avaliacao = criar_avaliacao_negativa(db)

    primeira = models.RecuperacaoAvaliacao(
        barbearia_slug="tenant-a",
        avaliacao_id=avaliacao.id,
    )

    db.add(primeira)
    db.commit()

    duplicada = models.RecuperacaoAvaliacao(
        barbearia_slug="tenant-a",
        avaliacao_id=avaliacao.id,
    )

    db.add(duplicada)

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()

    quantidade = (
        db.query(models.RecuperacaoAvaliacao)
        .filter(
            models.RecuperacaoAvaliacao.barbearia_slug
            == "tenant-a",
            models.RecuperacaoAvaliacao.avaliacao_id
            == avaliacao.id,
        )
        .count()
    )

    assert quantidade == 1
