"""Regressoes de seguranca do login do cliente final."""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import security
from models import ContaClienteFinal
from security import criar_token_acesso
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
    validar_sessao_cliente_final,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    ContaClienteFinal.__table__.create(bind=engine)

    try:
        with Session(engine) as sessao:
            agora = datetime.now(timezone.utc).replace(
                tzinfo=None
            )

            conta = ContaClienteFinal(
                nome="Cliente Teste",
                email="cliente@example.com",
                senha_hash="hash-de-teste",
                email_confirmado_em=agora,
                ativo=True,
                criado_em=agora,
                atualizado_em=agora,
            )

            sessao.add(conta)
            sessao.commit()
            yield sessao, conta.id
    finally:
        engine.dispose()


def test_token_expirado_rejeitado(db):
    sessao, conta_id = db

    expiracao = datetime.now(timezone.utc) - timedelta(
        minutes=1
    )

    token = jwt.encode(
        {
            "sub": str(conta_id),
            "tipo_conta": "cliente_final",
            "finalidade": "sessao_cliente_final",
            "exp": expiracao,
        },
        security.SECRET_KEY,
        algorithm=security.ALGORITHM,
    )

    with pytest.raises(
        (HTTPException, CredenciaisClienteInvalidas)
    ):
        validar_sessao_cliente_final(
            db=sessao,
            token=token,
        )


def test_token_admin_rejeitado(db):
    sessao, _ = db

    token = criar_token_acesso(
        {
            "sub": "1",
            "tipo_conta": "tenant_admin",
            "role": "tenant_admin",
            "tenant_slug": "engenharia-de-bits-teste",
        }
    )

    with pytest.raises(CredenciaisClienteInvalidas):
        validar_sessao_cliente_final(
            db=sessao,
            token=token,
        )


def test_token_cliente_com_papel_admin_rejeitado(db):
    sessao, conta_id = db

    token = criar_token_acesso(
        {
            "sub": str(conta_id),
            "tipo_conta": "cliente_final",
            "finalidade": "sessao_cliente_final",
            "role": "tenant_admin",
            "tenant_slug": "engenharia-de-bits-teste",
        }
    )

    with pytest.raises(CredenciaisClienteInvalidas):
        validar_sessao_cliente_final(
            db=sessao,
            token=token,
        )
