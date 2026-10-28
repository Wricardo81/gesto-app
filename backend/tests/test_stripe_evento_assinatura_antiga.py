import runpy
from pathlib import Path


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_ordem_eventos_financeiros.py"
)


def preparar():
    contexto = runpy.run_path(str(BASE))
    empresa, banco, assinatura, _, _, _ = (
        contexto["criar_cenario"]()
    )

    empresa.stripe_subscription_id = "sub_nova"
    empresa.status_assinatura = "active"
    empresa.status_pagamento = "em_dia"
    empresa.plano_ativo = True

    return empresa, banco, assinatura


def evento_assinatura(identificador, status):
    return {
        "id": identificador,
        "metadata": {
            "barbearia_id": "1",
        },
        "status": status,
    }


def test_active_antigo_nao_substitui_assinatura_atual():
    empresa, banco, assinatura = preparar()

    assinatura(
        banco,
        evento_assinatura("sub_antiga", "active"),
        commit=False,
    )

    assert empresa.stripe_subscription_id == "sub_nova"
    assert empresa.status_assinatura == "active"
    assert empresa.status_pagamento == "em_dia"
    assert empresa.plano_ativo is True


def test_cancelamento_antigo_nao_desativa_assinatura_atual():
    empresa, banco, assinatura = preparar()

    assinatura(
        banco,
        evento_assinatura("sub_antiga", "canceled"),
        commit=False,
    )

    assert empresa.stripe_subscription_id == "sub_nova"
    assert empresa.status_assinatura == "active"
    assert empresa.status_pagamento == "em_dia"
    assert empresa.plano_ativo is True


def test_atualizacao_da_assinatura_vigente_e_permitida():
    empresa, banco, assinatura = preparar()

    assinatura(
        banco,
        evento_assinatura("sub_nova", "past_due"),
        commit=False,
    )

    assert empresa.stripe_subscription_id == "sub_nova"
    assert empresa.status_assinatura == "past_due"
    assert empresa.status_pagamento == "pendente"
    assert banco.commits == 0
