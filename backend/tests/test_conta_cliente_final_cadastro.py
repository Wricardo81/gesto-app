"""Testes isolados do cadastro do cliente final."""

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from sqlalchemy.exc import IntegrityError
import pytest

from models import ContaClienteFinal
from security import verificar_senha
from services.conta_cliente_final_service import (
    criar_conta_cliente_final,
    validar_dados_conta_cliente,
)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    ContaClienteFinal.__table__.create(bind=engine)

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


def cadastrar(db, **alteracoes):
    dados = {
        "nome": "Cliente de Teste",
        "email": "  CLIENTE@EXAMPLE.COM ",
        "senha": "SenhaDeTeste2026!",
        "telefone": "81999999999",
    }
    dados.update(alteracoes)

    return criar_conta_cliente_final(db=db, **dados)


def test_cadastro_normaliza_email(db):
    conta = cadastrar(db)
    assert conta.email == "cliente@example.com"
    assert conta.nome == "Cliente de Teste"


def test_senha_e_armazenada_com_hash_real(db):
    conta = cadastrar(db)

    assert conta.senha_hash != "SenhaDeTeste2026!"
    assert verificar_senha(
        "SenhaDeTeste2026!", conta.senha_hash
    )
    assert not verificar_senha(
        "SenhaIncorreta2026!", conta.senha_hash
    )


def test_conta_inicialmente_nao_confirmada(db):
    conta = cadastrar(db)

    assert conta.email_confirmado_em is None
    assert conta.ativo is True


def test_email_duplicado_e_rejeitado(db):
    cadastrar(db)

    with pytest.raises(ValueError):
        cadastrar(
            db,
            email="cliente@example.com",
        )


def test_senha_curta_e_rejeitada():
    with pytest.raises(ValueError):
        validar_dados_conta_cliente(
            nome="Cliente Teste",
            email="cliente@example.com",
            senha="curta",
        )


def test_telefone_invalido_e_rejeitado():
    with pytest.raises(ValueError):
        validar_dados_conta_cliente(
            nome="Cliente Teste",
            email="cliente@example.com",
            senha="SenhaDeTeste2026!",
            telefone="123",
        )


def test_senha_acima_limite_bcrypt_e_rejeitada():
    with pytest.raises(ValueError):
        validar_dados_conta_cliente(
            nome="Cliente Teste",
            email="cliente@example.com",
            senha="A" * 73,
        )


def test_conta_nao_possui_tenant(db):
    conta = cadastrar(db)

    assert not hasattr(conta, "barbearia_slug")
