import runpy
from pathlib import Path


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_checkout_atrasado_comportamental.py"
)


def ferramentas():
    contexto = runpy.run_path(str(BASE))
    return (
        contexto["empresa"],
        contexto["checkout"],
        contexto["executar_checkout"],
    )


def test_checkout_pago_de_sessao_antiga_nao_substitui_contrato():
    criar_empresa, criar_checkout, executar = ferramentas()

    atual = criar_empresa(
        "active",
        "em_dia",
        True,
        "sub_nova",
    )

    atual.stripe_checkout_session_id = "cs_atual"

    evento = criar_checkout(
        "evt_checkout_sessao_antiga_pago",
        "sub_antiga",
        "paid",
    )

    # O simulador gera o ID cs_teste.
    assert evento["data"]["object"]["id"] == "cs_teste"

    executar(atual, evento)

    assert atual.stripe_checkout_session_id == "cs_atual"
    assert atual.stripe_subscription_id == "sub_nova"
    assert atual.status_assinatura == "active"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True


def test_checkout_pendente_de_sessao_antiga_nao_bloqueia():
    criar_empresa, criar_checkout, executar = ferramentas()

    atual = criar_empresa(
        "active",
        "em_dia",
        True,
        "sub_nova",
    )

    atual.stripe_checkout_session_id = "cs_atual"

    evento = criar_checkout(
        "evt_checkout_sessao_antiga_pendente",
        "sub_antiga",
        "unpaid",
    )

    executar(atual, evento)

    assert atual.stripe_checkout_session_id == "cs_atual"
    assert atual.stripe_subscription_id == "sub_nova"
    assert atual.status_assinatura == "active"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True


def test_nova_sessao_correspondente_permite_recontratacao():
    criar_empresa, criar_checkout, executar = ferramentas()

    atual = criar_empresa(
        "canceled",
        "cancelado",
        False,
        "sub_antiga",
    )

    # A criacao de uma nova contratacao substituiu o ID
    # da sessao esperada, sem alterar o subscription_id antigo.
    atual.stripe_checkout_session_id = "cs_teste"

    evento = criar_checkout(
        "evt_checkout_sessao_nova",
        "sub_nova",
        "paid",
    )

    executar(atual, evento)

    assert atual.stripe_checkout_session_id == "cs_teste"
    assert atual.stripe_subscription_id == "sub_nova"
    assert atual.status_assinatura == "ativa"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True
