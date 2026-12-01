"""Testes reais de login e isolamento de contas."""

from datetime import datetime, timezone

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import ContaClienteFinal
from security import (
    criar_token_acesso,
    gerar_hash_senha,
    validar_tipo_conta_jwt,
)
from fastapi import HTTPException

from services.login_cliente_final_service import (
    autenticar_cliente_final,
    validar_sessao_cliente_final,
    CredenciaisClienteInvalidas,
)


@pytest.fixture
def db():
    engine = create_engine("sqlite://")
    ContaClienteFinal.__table__.create(bind=engine)

    try:
        with Session(engine) as sessao:
            yield sessao
    finally:
        engine.dispose()


@pytest.fixture
def conta(db):
    agora = datetime.now(timezone.utc).replace(tzinfo=None)

    registro = ContaClienteFinal(
        nome="Cliente Teste",
        email="cliente@example.com",
        telefone="81999999999",
        senha_hash=gerar_hash_senha("SenhaSegura2026!"),
        ativo=True,
        email_confirmado_em=agora,
        criado_em=agora,
        atualizado_em=agora,
    )

    db.add(registro)
    db.commit()
    db.refresh(registro)
    return registro


def fazer_login(db, senha="SenhaSegura2026!"):
    return autenticar_cliente_final(
        db=db,
        email=" CLIENTE@EXAMPLE.COM ",
        senha=senha,
    )


def test_cliente_confirmado_consegue_login(db, conta):
    resultado = fazer_login(db)

    assert resultado["token_type"] == "bearer"
    assert resultado["cliente_id"] == conta.id

    autenticado = validar_sessao_cliente_final(
        db=db,
        token=resultado["access_token"],
    )

    assert autenticado.id == conta.id


def test_senha_errada_rejeitada(db, conta):
    with pytest.raises(CredenciaisClienteInvalidas):
        fazer_login(db, senha="SenhaIncorreta2026!")


def test_email_nao_confirmado_rejeitado(db, conta):
    conta.email_confirmado_em = None
    db.commit()

    with pytest.raises(CredenciaisClienteInvalidas):
        fazer_login(db)


def test_conta_inativa_rejeitada(db, conta):
    resultado = fazer_login(db)

    conta.ativo = False
    db.commit()

    with pytest.raises(CredenciaisClienteInvalidas):
        validar_sessao_cliente_final(
            db=db,
            token=resultado["access_token"],
        )


def test_tokens_cliente_e_admin_sao_isolados(db, conta):
    resultado = fazer_login(db)

    from security import decodificar_token

    payload_cliente = decodificar_token(
        resultado["access_token"]
    )

    with pytest.raises(HTTPException) as erro:
        validar_tipo_conta_jwt(payload_cliente)

    assert erro.value.status_code == 401

    token_admin = criar_token_acesso(
        {
            "sub": "admin-123",
            "tipo_conta": "tenant_admin",
            "role": "tenant_admin",
            "tenant_slug": "engenharia-de-bits-teste",
        }
    )

    with pytest.raises(CredenciaisClienteInvalidas):
        validar_sessao_cliente_final(
            db=db,
            token=token_admin,
        )
