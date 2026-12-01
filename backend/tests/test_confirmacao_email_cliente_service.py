"""Testes do servico de confirmacao de e-mail."""

from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services.confirmacao_email_cliente_service import (
    emitir_token_confirmacao_email,
    confirmar_email_cliente,
    calcular_hash_token_confirmacao,
    agora_utc,
)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    ContaClienteFinal.__table__.create(bind=engine)
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


@pytest.fixture
def conta(db):
    agora = agora_utc()

    registro = ContaClienteFinal(
        nome="Cliente Teste",
        email="cliente@example.com",
        telefone="81999999999",
        senha_hash="hash-ficticio-apenas-para-teste",
        ativo=True,
        criado_em=agora,
        atualizado_em=agora,
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)

    return registro


def test_emissao_gera_token_sem_persistir_valor_original(db, conta):
    token = emitir_token_confirmacao_email(
        db=db, conta_id=conta.id
    )

    registro = db.query(TokenConfirmacaoEmailCliente).one()

    assert isinstance(token, str)
    assert len(token) >= 32
    assert registro.token_hash != token
    assert registro.token_hash == calcular_hash_token_confirmacao(token)


def test_token_expira_em_trinta_minutos(db, conta):
    emitir_token_confirmacao_email(db=db, conta_id=conta.id)

    registro = db.query(TokenConfirmacaoEmailCliente).one()

    assert registro.expira_em - registro.criado_em == timedelta(
        minutes=30
    )


def test_confirmacao_valida_atualiza_conta(db, conta):
    token = emitir_token_confirmacao_email(
        db=db, conta_id=conta.id
    )

    assert confirmar_email_cliente(db=db, token=token) is True

    db.refresh(conta)
    assert conta.email_confirmado_em is not None


def test_token_nao_pode_ser_reutilizado(db, conta):
    token = emitir_token_confirmacao_email(
        db=db, conta_id=conta.id
    )

    assert confirmar_email_cliente(db=db, token=token) is True
    assert confirmar_email_cliente(db=db, token=token) is False


def test_token_desconhecido_e_rejeitado(db, conta):
    assert confirmar_email_cliente(
        db=db, token="token-inexistente"
    ) is False


def test_token_expirado_e_rejeitado(db, conta):
    token = emitir_token_confirmacao_email(
        db=db, conta_id=conta.id
    )

    registro = db.query(TokenConfirmacaoEmailCliente).one()
    registro.expira_em = agora_utc() - timedelta(seconds=1)
    db.commit()

    assert confirmar_email_cliente(db=db, token=token) is False


def test_nova_emissao_invalida_token_anterior(db, conta):
    primeiro = emitir_token_confirmacao_email(
        db=db, conta_id=conta.id
    )
    segundo = emitir_token_confirmacao_email(
        db=db, conta_id=conta.id
    )

    assert primeiro != segundo
    assert confirmar_email_cliente(db=db, token=primeiro) is False
    assert confirmar_email_cliente(db=db, token=segundo) is True


def test_conta_inativa_nao_recebe_token(db, conta):
    conta.ativo = False
    db.commit()

    with pytest.raises(ValueError):
        emitir_token_confirmacao_email(
            db=db, conta_id=conta.id
        )


def test_conta_ja_confirmada_nao_recebe_novo_token(db, conta):
    conta.email_confirmado_em = agora_utc()
    db.commit()

    with pytest.raises(ValueError):
        emitir_token_confirmacao_email(
            db=db, conta_id=conta.id
        )
