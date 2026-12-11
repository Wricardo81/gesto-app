"""Testes isolados da conta global de cliente final."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import ContaClienteFinal


@pytest.fixture
def sessao():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    ContaClienteFinal.__table__.create(bind=engine)

    with Session(engine) as db:
        yield db

    engine.dispose()


def criar_conta(db, email="cliente@example.com"):
    agora = datetime.now(timezone.utc).replace(tzinfo=None)

    conta = ContaClienteFinal(
        nome="Cliente Teste",
        email=email,
        telefone="11999999999",
        senha_hash="hash-ficticio-apenas-para-teste",
        criado_em=agora,
        atualizado_em=agora,
    )

    db.add(conta)
    db.commit()
    db.refresh(conta)
    return conta


def test_criar_conta_global(sessao):
    conta = criar_conta(sessao)

    assert conta.id is not None
    assert conta.email == "cliente@example.com"
    assert conta.ativo is True


def test_email_duplicado_rejeitado(sessao):
    criar_conta(sessao)

    with pytest.raises(IntegrityError):
        criar_conta(sessao)


def test_email_confirmado_inicialmente_ausente(sessao):
    conta = criar_conta(sessao)

    assert conta.email_confirmado_em is None


def test_conta_nao_depende_de_tenant(sessao):
    conta = criar_conta(sessao)

    assert conta.id is not None
    assert not hasattr(conta, "barbearia_slug")


def test_campo_senha_hash_persistido(sessao):
    conta = criar_conta(sessao)

    assert conta.senha_hash == (
        "hash-ficticio-apenas-para-teste"
    )
