from types import SimpleNamespace
from unittest.mock import patch

import pytest

from services.acesso_empresa_service import (
    obter_diagnostico_acesso_empresa,
)


def empresa(*, assinatura, pagamento, ativo, admin):
    return SimpleNamespace(
        slug="tenant-acesso-integrado",
        status_assinatura=assinatura,
        status_pagamento=pagamento,
        plano_ativo=ativo,
        acesso_bloqueado_admin=admin,
    )


def diagnostico(objeto, *, trial_valido):
    resumo = {
        "trial_expirado": not trial_valido,
        "trial_expirado_por_dias": not trial_valido,
        "trial_expirado_por_agendamentos": False,
        "assinatura_ativa": False,
        "acesso_liberado": trial_valido,
    }

    with patch(
        "services.acesso_empresa_service.tenant_pode_receber_agendamento",
        return_value=(trial_valido, resumo),
    ):
        return obter_diagnostico_acesso_empresa(
            db=None,
            empresa=objeto,
        )


@pytest.mark.parametrize(
    "assinatura,pagamento,ativo,admin,trial,esperado",
    [
        ("checkout_criado", "pendente", False, False, True, True),
        ("checkout_mercado_pago_criado", "pendente", False, False, True, True),
        ("checkout_criado", "pendente", False, False, False, False),
        ("checkout_criado", "pendente", False, True, True, False),
        ("checkout_criado", "pendente", False, None, True, False),
        ("trial", "trial", False, True, True, False),
        ("active", "em_dia", True, True, False, False),
        ("active", "em_dia", True, None, False, True),
        ("canceled", "cancelado", False, False, True, False),
        ("desativada", "cancelado", False, True, True, False),
    ],
)
def test_acesso_empresa_respeita_politica(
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

    resultado = diagnostico(objeto, trial_valido=trial)

    assert resultado["acesso_liberado"] is esperado


def test_checkout_nao_e_assinatura_paga():
    objeto = empresa(
        assinatura="checkout_criado",
        pagamento="pendente",
        ativo=False,
        admin=False,
    )

    resultado = diagnostico(objeto, trial_valido=True)

    assert resultado["acesso_liberado"] is True
    assert resultado["assinatura_ativa"] is False


def test_trial_expirado_nao_e_reaberto_pelo_checkout():
    objeto = empresa(
        assinatura="checkout_criado",
        pagamento="pendente",
        ativo=False,
        admin=False,
    )

    resultado = diagnostico(objeto, trial_valido=False)

    assert resultado["acesso_liberado"] is False
