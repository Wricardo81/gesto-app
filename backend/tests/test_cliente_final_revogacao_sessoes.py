"""Recuperar senha invalida todas as sessoes anteriores."""

from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)
from services.login_cliente_final_service import (
    autenticar_cliente_final,
    validar_sessao_cliente_final,
    CredenciaisClienteInvalidas,
)
from services.recuperacao_senha_cliente_final_service import (
    emitir_token_recuperacao_cliente,
    redefinir_senha_cliente,
)
from security import gerar_hash_senha
import pytest


def test_recuperacao_invalida_sessoes_antigas():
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

            sessao_antiga = autenticar_cliente_final(
                db=db,
                email=conta.email,
                senha="SenhaOriginal2026!",
            )

            assert validar_sessao_cliente_final(
                db=db,
                token=sessao_antiga["access_token"],
            ).id == conta.id

            token_recuperacao = emitir_token_recuperacao_cliente(
                db=db,
                conta_id=conta.id,
            )

            assert redefinir_senha_cliente(
                db=db,
                token=token_recuperacao,
                nova_senha="NovaSenhaSegura2026!",
            ) is True

            db.refresh(conta)
            assert conta.sessao_versao == 1

            with pytest.raises(CredenciaisClienteInvalidas):
                validar_sessao_cliente_final(
                    db=db,
                    token=sessao_antiga["access_token"],
                )

            with pytest.raises(CredenciaisClienteInvalidas):
                autenticar_cliente_final(
                    db=db,
                    email=conta.email,
                    senha="SenhaOriginal2026!",
                )

            sessao_nova = autenticar_cliente_final(
                db=db,
                email=conta.email,
                senha="NovaSenhaSegura2026!",
            )

            assert validar_sessao_cliente_final(
                db=db,
                token=sessao_nova["access_token"],
            ).id == conta.id

    finally:
        engine.dispose()
