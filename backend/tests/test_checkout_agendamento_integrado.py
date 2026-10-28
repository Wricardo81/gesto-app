from datetime import datetime, timedelta
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from services import agendamento_service
from test_agendamento_validacao_acesso_regressao import (
    ProximaConsultaProfissional,
    preparar_cenario_real,
)


@pytest.mark.parametrize(
    "assinatura",
    [
        "checkout_criado",
        "checkout_mercado_pago_criado",
    ],
)
def test_checkout_pendente_trial_valido_permite_agendamento(
    assinatura,
):
    banco, dados = preparar_cenario_real(
        status_pagamento="pendente"
    )

    banco.empresa.status_assinatura = assinatura
    banco.empresa.plano_ativo = False
    banco.empresa.acesso_bloqueado_admin = False
    banco.empresa.periodo_trial_ate = (
        datetime.utcnow() + timedelta(days=7)
    )

    with (
        patch(
            "services.trial_service.contar_agendamentos_trial",
            return_value=0,
        ),
        pytest.raises(ProximaConsultaProfissional),
    ):
        agendamento_service.criar_novo_agendamento(
            banco,
            "tenant-teste",
            dados,
        )

    assert banco.consultou_profissional is True


def test_checkout_trial_expirado_bloqueia():
    banco, dados = preparar_cenario_real(
        status_pagamento="pendente"
    )

    banco.empresa.status_assinatura = "checkout_criado"
    banco.empresa.plano_ativo = False
    banco.empresa.acesso_bloqueado_admin = False

    with (
        patch(
            "services.trial_service.contar_agendamentos_trial",
            return_value=0,
        ),
        pytest.raises(HTTPException) as erro,
    ):
        agendamento_service.criar_novo_agendamento(
            banco,
            "tenant-teste",
            dados,
        )

    assert erro.value.status_code == 402
    assert banco.consultou_profissional is False


def test_checkout_bloqueio_admin_prevalece():
    banco, dados = preparar_cenario_real(
        status_pagamento="pendente"
    )

    banco.empresa.status_assinatura = "checkout_criado"
    banco.empresa.plano_ativo = False
    banco.empresa.acesso_bloqueado_admin = True
    banco.empresa.periodo_trial_ate = (
        datetime.utcnow() + timedelta(days=7)
    )

    with (
        patch(
            "services.trial_service.contar_agendamentos_trial",
            return_value=0,
        ),
        pytest.raises(HTTPException) as erro,
    ):
        agendamento_service.criar_novo_agendamento(
            banco,
            "tenant-teste",
            dados,
        )

    assert erro.value.status_code == 402
    assert banco.consultou_profissional is False


def test_checkout_pagamento_cancelado_bloqueia():
    banco, dados = preparar_cenario_real(
        status_pagamento="cancelado"
    )

    banco.empresa.status_assinatura = "checkout_criado"
    banco.empresa.plano_ativo = False
    banco.empresa.acesso_bloqueado_admin = False
    banco.empresa.periodo_trial_ate = (
        datetime.utcnow() + timedelta(days=7)
    )

    with (
        patch(
            "services.trial_service.contar_agendamentos_trial",
            return_value=0,
        ),
        pytest.raises(HTTPException) as erro,
    ):
        agendamento_service.criar_novo_agendamento(
            banco,
            "tenant-teste",
            dados,
        )

    assert erro.value.status_code == 402
    assert banco.consultou_profissional is False
