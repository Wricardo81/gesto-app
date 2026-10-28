import runpy
from pathlib import Path

import pytest


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_consulta_assinatura_validada.py"
)


def ferramentas():
    contexto = runpy.run_path(str(BASE))
    return (
        contexto["carregar_consulta"],
        contexto["assinatura_simulada"],
        contexto["consultar"],
    )


def test_falha_da_api_nao_e_convertida_em_sucesso():
    carregar, assinatura, consultar = ferramentas()

    funcao, chamadas = carregar(
        assinatura()
    )

    def indisponivel(identificador):
        chamadas.append(identificador)
        raise RuntimeError("Stripe temporariamente indisponivel")

    funcao.__globals__["stripe"].Subscription.retrieve = indisponivel

    with pytest.raises(
        RuntimeError,
        match="Stripe temporariamente indisponivel",
    ):
        consultar(funcao)

    assert chamadas == ["sub_nova"]


@pytest.mark.parametrize(
    "subscription_id,barbearia_id,customer_id",
    [
        ("", 1, "cus_correto"),
        ("sub_nova", None, "cus_correto"),
        ("sub_nova", 1, ""),
    ],
)
def test_identificadores_ausentes_bloqueiam_consulta(
    subscription_id,
    barbearia_id,
    customer_id,
):
    carregar, assinatura, _ = ferramentas()

    funcao, chamadas = carregar(
        assinatura()
    )

    with pytest.raises(ValueError):
        funcao(
            subscription_id=subscription_id,
            barbearia_id=barbearia_id,
            customer_id=customer_id,
        )

    assert chamadas == []


@pytest.mark.parametrize(
    "resposta",
    [
        None,
        [],
        "resposta_invalida",
    ],
)
def test_resposta_invalida_gera_erro_controlado(resposta):
    carregar, _, consultar = ferramentas()

    funcao, chamadas = carregar(resposta)

    with pytest.raises(
        ValueError,
        match="Resposta Stripe invalida",
    ):
        consultar(funcao)

    assert chamadas == ["sub_nova"]
