"""Testes isolados da recuperacao de senha."""

from datetime import timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)
from security import gerar_hash_senha, verificar_senha
from services.recuperacao_senha_cliente_final_service import (
    agora_utc,
    emitir_token_recuperacao_cliente,
    redefinir_senha_cliente,
    hash_token_recuperacao,
)


@pytest.fixture
def ambiente():
    engine = create_engine("sqlite://")

    ContaClienteFinal.__table__.create(bind=engine)
    TokenRecuperacaoSenhaClienteFinal.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            momento = agora_utc()

            conta = ContaClienteFinal(
                nome="Cliente Teste",
                email="cliente@example.com",
                senha_hash=gerar_hash_senha("SenhaOriginal2026!"),
                email_confirmado_em=momento,
                ativo=True,
                criado_em=momento,
                atualizado_em=momento,
            )

            db.add(conta)
            db.commit()
            db.refresh(conta)

            yield db, conta
    finally:
        engine.dispose()


def test_token_original_nao_e_persistido(ambiente):
    db, conta = ambiente

    token = emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )
    registro = db.query(TokenRecuperacaoSenhaClienteFinal).one()

    assert registro.token_hash != token
    assert registro.token_hash == hash_token_recuperacao(token)


def test_validade_de_trinta_minutos(ambiente):
    db, conta = ambiente

    emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )
    registro = db.query(TokenRecuperacaoSenhaClienteFinal).one()

    assert registro.expira_em - registro.criado_em == timedelta(
        minutes=30
    )


def test_redefinicao_valida_altera_senha(ambiente):
    db, conta = ambiente

    token = emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )

    assert redefinir_senha_cliente(
        db=db,
        token=token,
        nova_senha="NovaSenhaSegura2026!",
    ) is True

    db.refresh(conta)

    assert verificar_senha(
        "NovaSenhaSegura2026!", conta.senha_hash
    )
    assert not verificar_senha(
        "SenhaOriginal2026!", conta.senha_hash
    )


def test_token_nao_pode_ser_reutilizado(ambiente):
    db, conta = ambiente

    token = emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )

    assert redefinir_senha_cliente(
        db=db, token=token,
        nova_senha="NovaSenhaSegura2026!",
    ) is True

    assert redefinir_senha_cliente(
        db=db, token=token,
        nova_senha="OutraSenhaSegura2026!",
    ) is False


def test_token_expirado_rejeitado(ambiente):
    db, conta = ambiente

    token = emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )

    registro = db.query(TokenRecuperacaoSenhaClienteFinal).one()
    registro.expira_em = agora_utc() - timedelta(seconds=1)
    db.commit()

    assert redefinir_senha_cliente(
        db=db, token=token,
        nova_senha="NovaSenhaSegura2026!",
    ) is False


def test_nova_emissao_revoga_anterior(ambiente):
    db, conta = ambiente

    primeiro = emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )
    segundo = emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )

    assert primeiro != segundo

    assert redefinir_senha_cliente(
        db=db, token=primeiro,
        nova_senha="NovaSenhaSegura2026!",
    ) is False

    assert redefinir_senha_cliente(
        db=db, token=segundo,
        nova_senha="NovaSenhaSegura2026!",
    ) is True


def test_conta_inativa_nao_recebe_token(ambiente):
    db, conta = ambiente

    conta.ativo = False
    db.commit()

    with pytest.raises(ValueError):
        emitir_token_recuperacao_cliente(
            db=db, conta_id=conta.id
        )


def test_conta_sem_email_confirmado_nao_recebe_token(ambiente):
    db, conta = ambiente

    conta.email_confirmado_em = None
    db.commit()

    with pytest.raises(ValueError):
        emitir_token_recuperacao_cliente(
            db=db, conta_id=conta.id
        )


def test_senha_curta_rejeitada_sem_consumir_token(ambiente):
    db, conta = ambiente

    token = emitir_token_recuperacao_cliente(
        db=db, conta_id=conta.id
    )

    with pytest.raises(ValueError):
        redefinir_senha_cliente(
            db=db,
            token=token,
            nova_senha="curta",
        )

    assert redefinir_senha_cliente(
        db=db,
        token=token,
        nova_senha="NovaSenhaSegura2026!",
    ) is True
