from types import SimpleNamespace
from unittest.mock import patch

from services.acesso_empresa_service import (
    obter_diagnostico_acesso_empresa,
)
from services.acesso_tenant_service import (
    obter_diagnostico_acesso_tenant,
)


def empresa(*, assinatura, pagamento, ativo, admin=None):
    return SimpleNamespace(
        slug="tenant-trial-checkout",
        status_assinatura=assinatura,
        status_pagamento=pagamento,
        plano_ativo=ativo,
        acesso_bloqueado_admin=admin,
        vencimento_plano=None,
        dias_tolerancia=3,
    )


def diagnostico_empresa(objeto, *, trial_valido):
    resumo = {
        "trial_expirado": not trial_valido,
        "trial_expirado_por_dias": not trial_valido,
        "trial_expirado_por_agendamentos": False,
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


def test_checkout_pendente_trial_valido_deveria_permitir_empresa():
    objeto = empresa(
        assinatura="checkout_criado",
        pagamento="pendente",
        ativo=False,
        admin=False,
    )

    resultado = diagnostico_empresa(
        objeto,
        trial_valido=True,
    )

    assert resultado["acesso_liberado"] is True


def test_checkout_pendente_trial_expirado_bloqueia_empresa():
    objeto = empresa(
        assinatura="checkout_criado",
        pagamento="pendente",
        ativo=False,
    )

    resultado = diagnostico_empresa(
        objeto,
        trial_valido=False,
    )

    assert resultado["acesso_liberado"] is False


def test_checkout_pendente_nao_libera_tenant_sem_validacao():
    objeto = empresa(
        assinatura="checkout_criado",
        pagamento="pendente",
        ativo=False,
    )

    resultado = obter_diagnostico_acesso_tenant(objeto)

    assert resultado["acesso_ativo"] is False


def test_bloqueio_manual_durante_trial_deveria_impedir_acesso():
    objeto = empresa(
        assinatura="trial",
        pagamento="trial",
        ativo=False,
    )

    resultado = diagnostico_empresa(
        objeto,
        trial_valido=True,
    )

    assert resultado["acesso_liberado"] is False


def test_assinatura_cancelada_continua_bloqueada():
    objeto = empresa(
        assinatura="cancelada",
        pagamento="cancelado",
        ativo=False,
    )

    resultado = diagnostico_empresa(
        objeto,
        trial_valido=True,
    )

    assert resultado["acesso_liberado"] is False


def test_empresa_desativada_continua_bloqueada():
    objeto = empresa(
        assinatura="desativada",
        pagamento="pendente",
        ativo=False,
    )

    resultado = diagnostico_empresa(
        objeto,
        trial_valido=True,
    )

    assert resultado["acesso_liberado"] is False


def test_assinatura_paga_ativa_continua_liberada():
    objeto = empresa(
        assinatura="active",
        pagamento="em_dia",
        ativo=True,
    )

    resultado = diagnostico_empresa(
        objeto,
        trial_valido=False,
    )

    assert resultado["acesso_liberado"] is True



def test_checkout_legado_ambiguo_continua_bloqueado():
    objeto = empresa(
        assinatura="checkout_criado",
        pagamento="pendente",
        ativo=False,
        admin=None,
    )

    resultado = diagnostico_empresa(
        objeto,
        trial_valido=True,
    )

    assert resultado["acesso_liberado"] is False
