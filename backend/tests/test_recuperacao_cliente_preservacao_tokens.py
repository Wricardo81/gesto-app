"""Preservacao de links de recuperacao anteriores."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)
from security import gerar_hash_senha
from services.recuperacao_senha_cliente_final_service import (
    emitir_token_recuperacao_cliente,
    redefinir_senha_cliente,
    hash_token_recuperacao,
)


@pytest.fixture
def ambiente():
    engine = create_engine("sqlite://")

    ContaClienteFinal.__table__.create(bind=engine)
    TokenRecuperacaoSenhaClienteFinal.__table__.create(
        bind=engine
    )

    try:
        with Session(engine) as db:
            agora = datetime.now(timezone.utc).replace(
                tzinfo=None
            )

            conta = ContaClienteFinal(
                nome="Cliente Teste",
                email="cliente@example.com",
                senha_hash=gerar_hash_senha(
                    "SenhaOriginal2026!"
                ),
                email_confirmado_em=agora,
                ativo=True,
                criado_em=agora,
                atualizado_em=agora,
            )

            db.add(conta)
            db.commit()
            db.refresh(conta)

            yield db, conta

    finally:
        engine.dispose()


def test_padrao_continua_revogando_token_anterior(ambiente):
    db, conta = ambiente

    primeiro = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
    )

    segundo = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
    )

    registro_antigo = (
        db.query(TokenRecuperacaoSenhaClienteFinal)
        .filter_by(
            token_hash=hash_token_recuperacao(primeiro)
        )
        .one()
    )

    assert registro_antigo.revogado_em is not None
    assert primeiro != segundo


def test_emissao_opcional_preserva_token_anterior(ambiente):
    db, conta = ambiente

    primeiro = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
    )

    segundo = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
        revogar_anteriores=False,
    )

    registros = (
        db.query(TokenRecuperacaoSenhaClienteFinal)
        .all()
    )

    assert len(registros) == 2
    assert primeiro != segundo
    assert all(
        registro.revogado_em is None
        for registro in registros
    )


def test_link_anterior_preservado_pode_redefinir_senha(
    ambiente,
):
    db, conta = ambiente

    primeiro = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
    )

    emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
        revogar_anteriores=False,
    )

    resultado = redefinir_senha_cliente(
        db=db,
        token=primeiro,
        nova_senha="NovaSenhaSegura2026!",
    )

    assert resultado is True
