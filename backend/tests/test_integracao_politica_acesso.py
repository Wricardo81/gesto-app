from types import SimpleNamespace

import pytest

from services import politica_acesso_assinatura as politica


def empresa(
    *,
    assinatura,
    pagamento,
    ativo,
    admin,
):
    return SimpleNamespace(
        status_assinatura=assinatura,
        status_pagamento=pagamento,
        plano_ativo=ativo,
        acesso_bloqueado_admin=admin,
    )


@pytest.mark.parametrize(
    "nome,assinatura,pagamento,ativo,admin,trial,esperado",
    [
        (
            "trial_normal",
            "trial",
            "trial",
            True,
            False,
            True,
            True,
        ),
        (
            "checkout_stripe_valido",
            "checkout_criado",
            "pendente",
            False,
            False,
            True,
            True,
        ),
        (
            "checkout_mp_valido",
            "checkout_mercado_pago_criado",
            "pendente",
            False,
            False,
            True,
            True,
        ),
        (
            "checkout_stripe_expirado",
            "checkout_criado",
            "pendente",
            False,
            False,
            False,
            False,
        ),
        (
            "checkout_admin_bloqueado",
            "checkout_criado",
            "pendente",
            False,
            True,
            True,
            False,
        ),
        (
            "legado_ambiguo",
            "checkout_criado",
            "pendente",
            False,
            None,
            True,
            False,
        ),
        (
            "assinatura_cancelada",
            "canceled",
            "cancelado",
            False,
            False,
            True,
            False,
        ),
        (
            "empresa_desativada",
            "desativada",
            "cancelado",
            False,
            True,
            True,
            False,
        ),
        (
            "assinatura_paga",
            "active",
            "em_dia",
            True,
            False,
            False,
            True,
        ),
    ],
)
def test_integracao_decisao_de_acesso(
    nome,
    assinatura,
    pagamento,
    ativo,
    admin,
    trial,
    esperado,
):
    objeto = empresa(
        assinatura=assinatura,
        pagamento=pagamento,
        ativo=ativo,
        admin=admin,
    )

    resultado = politica.decidir_acesso_empresa(
        objeto,
        trial_valido=trial,
    )

    assert resultado.acesso_liberado is esperado, nome


def test_bloqueio_admin_prevalece_sobre_assinatura_paga():
    objeto = empresa(
        assinatura="active",
        pagamento="em_dia",
        ativo=True,
        admin=True,
    )

    resultado = politica.decidir_acesso_empresa(
        objeto,
        trial_valido=False,
    )

    assert resultado.acesso_liberado is False
    assert resultado.motivo == "BLOQUEIO_ADMINISTRATIVO"


def test_trial_nao_confirma_pagamento():
    objeto = empresa(
        assinatura="checkout_criado",
        pagamento="pendente",
        ativo=False,
        admin=False,
    )

    resultado = politica.decidir_acesso_empresa(
        objeto,
        trial_valido=True,
    )

    assert resultado.acesso_liberado is True
    assert resultado.motivo == "TRIAL_VALIDO"
