
"""Contratos de persistencia de sessoes verificadas.

Banco SQLite exclusivamente em memoria.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import SessaoVerificadaCliente
from services import cliente_verificacao_service as servico


CHAVE_TESTE = "segredo-exclusivo-para-testes-de-sessao"


@pytest.fixture()
def banco_sessoes():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    SessaoVerificadaCliente.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            yield db
    finally:
        engine.dispose()


def agora():
    return datetime.now(UTC).replace(tzinfo=None)


def criar(db, momento):
    return servico.criar_sessao_verificada_cliente(
        db=db,
        tenant_slug="tenant-a",
        telefone="5581999990001",
        chave_secreta=CHAVE_TESTE,
        agora=momento,
    )


def validar(db, token, momento, tenant="tenant-a",
            telefone="5581999990001"):
    return servico.validar_sessao_verificada_cliente(
        db=db,
        tenant_slug=tenant,
        telefone=telefone,
        token=token,
        chave_secreta=CHAVE_TESTE,
        agora=momento,
    )


def test_sessao_criada_armazena_apenas_hash(banco_sessoes):
    db = banco_sessoes
    momento = agora()

    token = criar(db, momento)
    db.flush()

    registro = db.query(SessaoVerificadaCliente).one()

    assert isinstance(token, str)
    assert len(token) >= 43
    assert registro.token_hash != token
    assert registro.barbearia_slug == "tenant-a"
    assert registro.telefone_cliente == "5581999990001"
    assert registro.expira_em == momento + timedelta(minutes=30)


def test_sessao_valida_autoriza_telefone_correto(banco_sessoes):
    db = banco_sessoes
    momento = agora()

    token = criar(db, momento)
    db.flush()

    assert validar(db, token, momento) is True


def test_sessao_nao_autoriza_outro_tenant(banco_sessoes):
    db = banco_sessoes
    momento = agora()

    token = criar(db, momento)
    db.flush()

    assert validar(db, token, momento, tenant="tenant-b") is False


def test_sessao_nao_autoriza_outro_telefone(banco_sessoes):
    db = banco_sessoes
    momento = agora()

    token = criar(db, momento)
    db.flush()

    assert validar(
        db, token, momento,
        telefone="5581999990002",
    ) is False


def test_sessao_expirada_ou_revogada_e_rejeitada(banco_sessoes):
    db = banco_sessoes
    momento = agora()

    token = criar(db, momento)
    db.flush()

    assert validar(
        db, token, momento + timedelta(minutes=30)
    ) is False

    registro = db.query(SessaoVerificadaCliente).one()
    registro.revogado_em = momento
    db.flush()

    assert validar(db, token, momento) is False


def test_token_incorreto_e_rejeitado(banco_sessoes):
    db = banco_sessoes
    momento = agora()

    criar(db, momento)
    db.flush()

    assert validar(
        db,
        "token-invalido-de-teste",
        momento,
    ) is False
