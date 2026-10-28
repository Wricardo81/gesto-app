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


def test_nova_contratacao_apos_cancelamento_e_permitida():
    criar_empresa, criar_checkout, executar = ferramentas()

    atual = criar_empresa(
        "canceled",
        "cancelado",
        False,
        "sub_antiga",
    )

    atual.stripe_checkout_session_id = "cs_teste"

    executar(
        atual,
        criar_checkout(
            "evt_nova_contratacao_001",
            "sub_nova",
            "paid",
        ),
    )

    assert atual.stripe_subscription_id == "sub_nova"
    assert atual.status_assinatura == "ativa"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True


def test_checkout_pago_antigo_nao_substitui_assinatura_nova():
    criar_empresa, criar_checkout, executar = ferramentas()

    atual = criar_empresa(
        "active",
        "em_dia",
        True,
        "sub_nova",
    )

    # Sessao vigente diferente do checkout antigo cs_teste.
    atual.stripe_checkout_session_id = "cs_atual"

    executar(
        atual,
        criar_checkout(
            "evt_antigo_pago_002",
            "sub_antiga",
            "paid",
        ),
    )

    assert atual.stripe_subscription_id == "sub_nova"
    assert atual.status_assinatura == "active"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True


def test_checkout_pendente_antigo_nao_bloqueia_assinatura_nova():
    criar_empresa, criar_checkout, executar = ferramentas()

    atual = criar_empresa(
        "active",
        "em_dia",
        True,
        "sub_nova",
    )

    # Sessao vigente diferente do checkout antigo cs_teste.
    atual.stripe_checkout_session_id = "cs_atual"

    executar(
        atual,
        criar_checkout(
            "evt_antigo_pendente_003",
            "sub_antiga",
            "unpaid",
        ),
    )

    assert atual.stripe_subscription_id == "sub_nova"
    assert atual.status_assinatura == "active"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True
