"""Estrutura de recuperacao de senha do cliente final."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    ContaClienteFinal.__table__.create(bind=engine)
    TokenRecuperacaoSenhaClienteFinal.__table__.create(
        bind=engine
    )

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


@pytest.fixture
def conta(db):
    agora = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    registro = ContaClienteFinal(
        nome="Cliente Teste",
        email="cliente@example.com",
        senha_hash="hash-ficticio",
        ativo=True,
        email_confirmado_em=agora,
        criado_em=agora,
        atualizado_em=agora,
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)

    return registro


def criar_token(db, conta_id, hash_token):
    agora = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    registro = TokenRecuperacaoSenhaClienteFinal(
        conta_cliente_id=conta_id,
        token_hash=hash_token,
        criado_em=agora,
        expira_em=agora + timedelta(minutes=30),
        utilizado_em=None,
        revogado_em=None,
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)

    return registro


def test_token_vinculado_a_conta(db, conta):
    registro = criar_token(db, conta.id, "a" * 64)

    assert registro.id is not None
    assert registro.conta_cliente_id == conta.id


def test_token_duplicado_rejeitado(db, conta):
    criar_token(db, conta.id, "b" * 64)

    with pytest.raises(IntegrityError):
        criar_token(db, conta.id, "b" * 64)


def test_expiracao_e_estado_inicial(db, conta):
    registro = criar_token(db, conta.id, "c" * 64)

    assert (
        registro.expira_em - registro.criado_em
        == timedelta(minutes=30)
    )

    assert registro.utilizado_em is None
    assert registro.revogado_em is None


def test_revogacao_e_utilizacao_persistidas(db, conta):
    registro = criar_token(db, conta.id, "d" * 64)

    momento = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    registro.utilizado_em = momento
    registro.revogado_em = momento

    db.commit()
    db.expire_all()

    recuperado = db.get(
        TokenRecuperacaoSenhaClienteFinal,
        registro.id,
    )

    assert recuperado.utilizado_em is not None
    assert recuperado.revogado_em is not None
