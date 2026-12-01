"""Testes isolados da solicitacao de recuperacao."""

from datetime import timedelta
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)
from security import gerar_hash_senha
from services import solicitacao_recuperacao_cliente_final_service as modulo
from services.recuperacao_senha_cliente_final_service import (
    emitir_token_recuperacao_cliente,
    hash_token_recuperacao,
)


BASE = "https://agenda.exemplo.com/recuperar-senha.html"


@pytest.fixture
def ambiente(monkeypatch):
    engine = create_engine("sqlite://")

    ContaClienteFinal.__table__.create(bind=engine)
    TokenRecuperacaoSenhaClienteFinal.__table__.create(
        bind=engine
    )

    envio = Mock(
        return_value={
            "transport": "fake",
            "accepted": True,
        }
    )

    monkeypatch.setattr(
        modulo,
        "enviar_email_recuperacao_cliente",
        envio,
    )

    try:
        with Session(engine) as db:
            agora = modulo.agora_utc()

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

            yield db, conta, envio

    finally:
        engine.dispose()


def solicitar(db, email="cliente@example.com"):
    return modulo.solicitar_recuperacao_senha_cliente(
        db=db,
        email=email,
        base_url_recuperacao=BASE,
    )


def registros(db):
    return (
        db.query(TokenRecuperacaoSenhaClienteFinal)
        .order_by(TokenRecuperacaoSenhaClienteFinal.id)
        .all()
    )


def test_conta_existente_recebe_solicitacao(ambiente):
    db, conta, envio = ambiente

    resposta = solicitar(db)

    assert resposta == modulo.RESPOSTA_GENERICA
    assert len(registros(db)) == 1
    assert registros(db)[0].revogado_em is None
    envio.assert_called_once()

    argumentos = envio.call_args.kwargs
    assert argumentos["email_destino"] == conta.email
    assert argumentos["base_url"] == BASE
    assert argumentos["token"] != registros(db)[0].token_hash


def test_email_desconhecido_resposta_generica(ambiente):
    db, _, envio = ambiente

    resposta = solicitar(db, "naoexiste@example.com")

    assert resposta == modulo.RESPOSTA_GENERICA
    assert len(registros(db)) == 0
    envio.assert_not_called()


def test_conta_nao_confirmada_nao_recebe_envio(ambiente):
    db, conta, envio = ambiente

    conta.email_confirmado_em = None
    db.commit()

    assert solicitar(db) == modulo.RESPOSTA_GENERICA
    assert len(registros(db)) == 0
    envio.assert_not_called()


def test_intervalo_de_60_segundos(ambiente):
    db, _, envio = ambiente

    solicitar(db)
    solicitar(db)

    assert len(registros(db)) == 1
    assert envio.call_count == 1


def test_limite_de_cinco_emissoes_por_hora(ambiente):
    db, conta, envio = ambiente

    for _ in range(5):
        token = emitir_token_recuperacao_cliente(
            db=db,
            conta_id=conta.id,
            revogar_anteriores=False,
        )
        registro = (
            db.query(TokenRecuperacaoSenhaClienteFinal)
            .filter_by(
                token_hash=hash_token_recuperacao(token)
            )
            .one()
        )
        registro.criado_em = (
            modulo.agora_utc()
            - timedelta(minutes=2)
        )
        db.commit()

    resposta = solicitar(db)

    assert resposta == modulo.RESPOSTA_GENERICA
    assert len(registros(db)) == 5
    envio.assert_not_called()


def test_falha_de_envio_preserva_link_anterior(ambiente):
    db, conta, envio = ambiente

    token_anterior = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
    )

    anterior = (
        db.query(TokenRecuperacaoSenhaClienteFinal)
        .filter_by(
            token_hash=hash_token_recuperacao(token_anterior)
        )
        .one()
    )

    anterior.criado_em = (
        modulo.agora_utc() - timedelta(seconds=61)
    )
    db.commit()

    envio.side_effect = modulo.ErroTransporteEmail(
        "Falha simulada."
    )

    resposta = solicitar(db)

    assert resposta == modulo.RESPOSTA_GENERICA

    db.refresh(anterior)
    assert anterior.revogado_em is None

    novos = registros(db)
    assert len(novos) == 2
    assert novos[1].revogado_em is not None


def test_envio_aceito_revoga_link_anterior(ambiente):
    db, conta, envio = ambiente

    token_anterior = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
    )

    anterior = (
        db.query(TokenRecuperacaoSenhaClienteFinal)
        .filter_by(
            token_hash=hash_token_recuperacao(token_anterior)
        )
        .one()
    )

    anterior.criado_em = (
        modulo.agora_utc() - timedelta(seconds=61)
    )
    db.commit()

    resposta = solicitar(db)

    assert resposta == modulo.RESPOSTA_GENERICA
    assert envio.call_count == 1

    db.refresh(anterior)
    assert anterior.revogado_em is not None

    novos = registros(db)
    assert len(novos) == 2
    assert novos[1].revogado_em is None


def test_resposta_nao_revela_token_ou_email(ambiente):
    db, conta, envio = ambiente

    resposta = solicitar(db)

    assert conta.email not in str(resposta)
    assert "token" not in str(resposta).lower()
    assert "senha" not in str(resposta).lower()
    assert envio.call_count == 1
