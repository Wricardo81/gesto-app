"""Falha no reenvio nao deve invalidar token anterior."""

from unittest.mock import Mock

from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services import reenvio_confirmacao_cliente_service as modulo
from services.confirmacao_email_cliente_service import (
    agora_utc,
    emitir_token_confirmacao_email,
    confirmar_email_cliente,
)


def test_falha_preserva_token_anterior(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    ContaClienteFinal.__table__.create(bind=engine)
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            momento = agora_utc()

            conta = ContaClienteFinal(
                nome="Cliente Teste",
                email="cliente@example.com",
                senha_hash="hash-de-teste",
                ativo=True,
                criado_em=momento,
                atualizado_em=momento,
            )
            db.add(conta)
            db.commit()
            db.refresh(conta)

            token_original = emitir_token_confirmacao_email(
                db=db,
                conta_id=conta.id,
            )

            def falhar(**dados):
                raise modulo.ErroTransporteEmail(
                    "Falha simulada."
                )

            monkeypatch.setattr(
                modulo,
                "enviar_email_confirmacao_cliente",
                falhar,
            )

            resposta = (
                modulo.solicitar_reenvio_confirmacao_cliente(
                    db=db,
                    email="cliente@example.com",
                    base_url_confirmacao=(
                        "https://agenda.exemplo.com/confirmar"
                    ),
                )
            )

            assert resposta == modulo.RESPOSTA_GENERICA

            assert confirmar_email_cliente(
                db=db,
                token=token_original,
            ) is True

    finally:
        engine.dispose()


def test_envio_nao_aceito_preserva_token_anterior(
    monkeypatch,
):
    engine = create_engine("sqlite://")

    ContaClienteFinal.__table__.create(bind=engine)
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            momento = agora_utc()

            conta = ContaClienteFinal(
                nome="Cliente Teste",
                email="cliente@example.com",
                senha_hash="hash-de-teste",
                ativo=True,
                criado_em=momento,
                atualizado_em=momento,
            )

            db.add(conta)
            db.commit()
            db.refresh(conta)

            original = emitir_token_confirmacao_email(
                db=db,
                conta_id=conta.id,
            )

            monkeypatch.setattr(
                modulo,
                "enviar_email_confirmacao_cliente",
                Mock(return_value={"accepted": False}),
            )

            modulo.solicitar_reenvio_confirmacao_cliente(
                db=db,
                email=conta.email,
                base_url_confirmacao=(
                    "https://agenda.exemplo.com/confirmar"
                ),
            )

            assert confirmar_email_cliente(
                db=db,
                token=original,
            ) is True

    finally:
        engine.dispose()
