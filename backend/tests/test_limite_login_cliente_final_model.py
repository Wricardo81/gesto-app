"""Estrutura persistente de limitacao do login."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import LimiteLoginClienteFinal


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    LimiteLoginClienteFinal.__table__.create(bind=engine)

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


def criar_registro(db, chave_hash):
    momento = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    registro = LimiteLoginClienteFinal(
        chave_hash=chave_hash,
        janela_inicio=momento,
        tentativas=0,
        bloqueado_ate=None,
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)

    return registro


def test_registro_inicial(db):
    registro = criar_registro(db, "a" * 64)

    assert registro.id is not None
    assert registro.tentativas == 0
    assert registro.bloqueado_ate is None


def test_chave_duplicada_rejeitada(db):
    criar_registro(db, "b" * 64)

    with pytest.raises(IntegrityError):
        criar_registro(db, "b" * 64)


def test_contador_persistido(db):
    registro = criar_registro(db, "c" * 64)

    registro.tentativas = 4
    db.commit()
    db.expire_all()

    recuperado = db.get(
        LimiteLoginClienteFinal,
        registro.id,
    )

    assert recuperado.tentativas == 4


def test_bloqueio_persistido(db):
    from datetime import timedelta

    registro = criar_registro(db, "d" * 64)

    registro.bloqueado_ate = (
        registro.janela_inicio + timedelta(minutes=15)
    )

    db.commit()
    db.expire_all()

    recuperado = db.get(
        LimiteLoginClienteFinal,
        registro.id,
    )

    assert recuperado.bloqueado_ate is not None
