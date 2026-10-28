import runpy
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import models


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_checkout_atrasado_comportamental.py"
)


def ferramentas():
    contexto = runpy.run_path(str(BASE))
    return (
        contexto["empresa"],
        contexto["checkout"],
        contexto["carregar_simulador"],
        contexto["SessaoTeste"],
    )


def executar_cenario(*, status_stripe, sessao="cs_teste", falha=None):
    criar_empresa, criar_checkout, carregar, ClasseSessao = ferramentas()
    carregar_webhook, entregar = carregar()

    atual = criar_empresa(
        "checkout_criado", "pendente", False, "sub_antiga"
    )
    atual.stripe_checkout_session_id = sessao
    atual.assinatura_renova_em = None
    atual.ultima_cobranca_status = None

    evento = criar_checkout(
        "evt_reconciliacao_" + status_stripe,
        "sub_nova",
        "paid",
    )

    consultas = []

    def consultar_assinatura(*, subscription_id, barbearia_id, customer_id):
        consultas.append((subscription_id, barbearia_id, customer_id))
        if falha is not None:
            raise falha

        return {
            "id": subscription_id,
            "metadata": {"barbearia_id": str(barbearia_id)},
            "customer": customer_id,
            "status": status_stripe,
            "current_period_end": 1791000000,
        }

    webhook = carregar_webhook(
        evento,
        lambda *args, **kwargs: None,
    )

    webhook.__globals__[
        "obter_assinatura_stripe_validada"
    ] = consultar_assinatura

    engine = create_engine("sqlite+pysqlite:///:memory:")
    models.EventoStripeRecebido.__table__.create(bind=engine)

    try:
        with ClasseSessao(engine, atual) as db:
            try:
                resposta = entregar(webhook, db)
                erro = None
            except Exception as excecao:
                resposta = None
                erro = excecao

        with Session(engine) as db:
            registros = db.query(
                models.EventoStripeRecebido
            ).all()
            estados = [registro.status for registro in registros]
    finally:
        engine.dispose()

    return atual, consultas, estados, resposta, erro


def test_checkout_pago_recupera_renovacao_da_assinatura_atual():
    atual, consultas, estados, resposta, erro = executar_cenario(
        status_stripe="active"
    )

    assert erro is None
    assert consultas == [("sub_nova", 1, "cus_teste")]
    assert atual.stripe_subscription_id == "sub_nova"
    assert atual.assinatura_renova_em == datetime.fromtimestamp(
        1791000000, UTC
    ).replace(tzinfo=None)
    assert estados == ["processado"]


def test_checkout_pago_nao_reativa_assinatura_cancelada_no_stripe():
    atual, consultas, estados, resposta, erro = executar_cenario(
        status_stripe="canceled"
    )

    assert erro is None
    assert consultas == [("sub_nova", 1, "cus_teste")]
    assert atual.plano_ativo is False
    assert atual.status_pagamento != "em_dia"
    assert atual.status_assinatura == "canceled"


def test_falha_de_consulta_nao_confirma_checkout():
    atual, consultas, estados, resposta, erro = executar_cenario(
        status_stripe="active",
        falha=RuntimeError("Stripe indisponivel"),
    )

    assert consultas == [("sub_nova", 1, "cus_teste")]
    assert isinstance(erro, RuntimeError)
    assert "Stripe indisponivel" in str(erro)
    assert "processado" not in estados


def test_sessao_antiga_nao_dispara_consulta_stripe():
    atual, consultas, estados, resposta, erro = executar_cenario(
        status_stripe="active",
        sessao="cs_sessao_atual_diferente",
    )

    assert erro is None
    assert consultas == []
    assert atual.stripe_subscription_id == "sub_antiga"
    assert atual.plano_ativo is False
    assert estados == ["ignorado"]
