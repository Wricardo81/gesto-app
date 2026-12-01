"""Testes do controle persistente de tentativas."""

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import LimiteLoginClienteFinal
from services.controle_login_cliente_final_db import (
    registrar_tentativa_login,
    limpar_tentativas_login,
)


INICIO = datetime(2026, 11, 3, 12, 0, 0)
CHAVE = "a" * 64


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    LimiteLoginClienteFinal.__table__.create(bind=engine)

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


def consumir(db, momento=INICIO, chave=CHAVE):
    return registrar_tentativa_login(
        db=db,
        chave_hash=chave,
        momento=momento,
    )


def test_primeira_tentativa_permitida(db):
    resultado = consumir(db)

    assert resultado["permitido"] is True
    assert resultado["tentativas"] == 1
    assert db.query(LimiteLoginClienteFinal).count() == 1


def test_cinco_tentativas_permitidas(db):
    resultados = [consumir(db) for _ in range(5)]

    assert all(r["permitido"] for r in resultados)
    assert resultados[-1]["tentativas"] == 5


def test_sexta_tentativa_bloqueada(db):
    for _ in range(5):
        consumir(db)

    resultado = consumir(db)

    assert resultado["permitido"] is False
    assert resultado["bloqueado_ate"] is not None


def test_bloqueio_continua_ativo(db):
    for _ in range(6):
        consumir(db)

    resultado = consumir(
        db, INICIO + timedelta(minutes=1)
    )

    assert resultado["permitido"] is False


def test_janela_expirada_reinicia_contagem(db):
    for _ in range(4):
        consumir(db)

    resultado = consumir(
        db, INICIO + timedelta(minutes=16)
    )

    assert resultado["permitido"] is True
    assert resultado["tentativas"] == 1


def test_limpeza_apos_login_bem_sucedido(db):
    consumir(db)
    consumir(db)

    limpar_tentativas_login(
        db=db,
        chave_hash=CHAVE,
    )

    assert db.query(LimiteLoginClienteFinal).count() == 0

    assert consumir(db)["tentativas"] == 1


def test_chaves_independentes(db):
    primeira = consumir(db, chave="a" * 64)
    segunda = consumir(db, chave="b" * 64)

    assert primeira["tentativas"] == 1
    assert segunda["tentativas"] == 1
    assert db.query(LimiteLoginClienteFinal).count() == 2


def test_chave_invalida_rejeitada(db):
    with pytest.raises(ValueError):
        consumir(db, chave="invalida")

    assert db.query(LimiteLoginClienteFinal).count() == 0
