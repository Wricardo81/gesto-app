import pytest

from services.politica_acesso_assinatura import decidir_acesso_assinatura


@pytest.mark.parametrize(
    "nome,assinatura,pagamento,trial,admin,legado,esperado",
    [
        ("trial", "trial", "trial", True, False, False, True),
        ("stripe", "checkout_criado", "pendente", True, False, False, True),
        (
            "mercado_pago",
            "checkout_mercado_pago_criado",
            "pendente",
            True,
            False,
            False,
            True,
        ),
        (
            "trial_expirado",
            "checkout_criado",
            "pendente",
            False,
            False,
            False,
            False,
        ),
        (
            "admin_trial",
            "trial",
            "trial",
            True,
            True,
            False,
            False,
        ),
        (
            "admin_checkout",
            "checkout_criado",
            "pendente",
            True,
            True,
            False,
            False,
        ),
        (
            "cancelada",
            "canceled",
            "cancelado",
            True,
            False,
            False,
            False,
        ),
        (
            "desativada",
            "desativada",
            "cancelado",
            True,
            False,
            False,
            False,
        ),
        (
            "paga",
            "active",
            "em_dia",
            False,
            False,
            False,
            True,
        ),
        (
            "legado",
            "checkout_criado",
            "pendente",
            True,
            False,
            True,
            False,
        ),
    ],
)
def test_matriz_acesso(
    nome,
    assinatura,
    pagamento,
    trial,
    admin,
    legado,
    esperado,
):
    resultado = decidir_acesso_assinatura(
        status_assinatura=assinatura,
        status_pagamento=pagamento,
        trial_valido=trial,
        bloqueio_admin=admin,
        legado_ambiguo=legado,
    )

    assert resultado.acesso_liberado is esperado, nome
    assert resultado.motivo


def test_bloqueio_admin_prevalece_sobre_pagamento():
    resultado = decidir_acesso_assinatura(
        status_assinatura="active",
        status_pagamento="em_dia",
        trial_valido=False,
        bloqueio_admin=True,
        legado_ambiguo=False,
    )

    assert resultado.acesso_liberado is False
    assert resultado.motivo == "BLOQUEIO_ADMINISTRATIVO"


def test_estado_financeiro_desconhecido_nao_libera():
    resultado = decidir_acesso_assinatura(
        status_assinatura="desconhecido",
        status_pagamento="pendente",
        trial_valido=False,
        bloqueio_admin=False,
        legado_ambiguo=False,
    )

    assert resultado.acesso_liberado is False


def test_trial_nao_equivale_a_pagamento_confirmado():
    resultado = decidir_acesso_assinatura(
        status_assinatura="checkout_criado",
        status_pagamento="pendente",
        trial_valido=True,
        bloqueio_admin=False,
        legado_ambiguo=False,
    )

    assert resultado.acesso_liberado is True
    assert resultado.motivo == "TRIAL_VALIDO"


@pytest.mark.parametrize(
    "assinatura",
    [
        "unpaid",
        "past_due",
        "mercado_pago_cancelled",
        "mercado_pago_rejected",
        "mercado_pago_refunded",
        "mercado_pago_charged_back",
    ],
)
def test_estados_bloqueados_nao_usam_trial(assinatura):
    resultado = decidir_acesso_assinatura(
        status_assinatura=assinatura,
        status_pagamento="pendente",
        trial_valido=True,
        bloqueio_admin=False,
        legado_ambiguo=False,
    )

    assert resultado.acesso_liberado is False
    assert resultado.motivo == "ASSINATURA_BLOQUEADA"


@pytest.mark.parametrize(
    "pagamento",
    ["cancelado", "vencido"],
)
def test_pagamento_bloqueado_prevalece_sobre_trial(pagamento):
    resultado = decidir_acesso_assinatura(
        status_assinatura="trial",
        status_pagamento=pagamento,
        trial_valido=True,
        bloqueio_admin=False,
        legado_ambiguo=False,
    )

    assert resultado.acesso_liberado is False
    assert resultado.motivo == "PAGAMENTO_BLOQUEADO"


def test_legado_ambiguo_bloqueia_ate_assinatura_paga():
    resultado = decidir_acesso_assinatura(
        status_assinatura="active",
        status_pagamento="em_dia",
        trial_valido=False,
        bloqueio_admin=False,
        legado_ambiguo=True,
    )

    assert resultado.acesso_liberado is False
    assert resultado.motivo == "LEGADO_AMBIGUO"


def test_normalizacao_de_status_preservada():
    resultado = decidir_acesso_assinatura(
        status_assinatura=" ACTIVE ",
        status_pagamento=" EM_DIA ",
        trial_valido=False,
        bloqueio_admin=False,
        legado_ambiguo=False,
    )

    assert resultado.acesso_liberado is True
    assert resultado.motivo == "ASSINATURA_CONFIRMADA"


def test_checkout_sem_trial_nao_confirma_assinatura():
    resultado = decidir_acesso_assinatura(
        status_assinatura="checkout_concluido",
        status_pagamento="pendente",
        trial_valido=False,
        bloqueio_admin=False,
        legado_ambiguo=False,
    )

    assert resultado.acesso_liberado is False
    assert resultado.motivo == "SEM_DIREITO_DE_ACESSO"
