from datetime import datetime, timedelta
from unittest.mock import patch

import pytest

import models
from routers import agendamento_router
from services import agendamento_service
from services.acesso_empresa_service import (
    validar_empresa_pode_operar,
)
from services.acesso_tenant_service import (
    validar_acesso_operacional_tenant,
)
from test_http_booking_publico import (
    ambiente_booking_publico,
    payload_agendamento,
)


def preparar_checkout(
    ambiente,
    monkeypatch,
    *,
    assinatura,
    pagamento,
    trial_valido,
    bloqueio_admin,
):
    # A fixture original desativa billing. Neste teste,
    # restauramos os validadores reais, sem modificar a fixture.
    monkeypatch.setattr(
        agendamento_router,
        "validar_empresa_pode_operar",
        validar_empresa_pode_operar,
    )
    monkeypatch.setattr(
        agendamento_service,
        "validar_acesso_operacional_tenant",
        validar_acesso_operacional_tenant,
    )

    Session = ambiente["Session"]
    db = Session()

    try:
        empresa = (
            db.query(models.Barbearia)
            .filter(models.Barbearia.slug == "tenant-booking")
            .one()
        )

        empresa.status_assinatura = assinatura
        empresa.status_pagamento = pagamento
        empresa.plano_ativo = False
        empresa.acesso_bloqueado_admin = bloqueio_admin

        if trial_valido:
            empresa.periodo_trial_ate = (
                datetime.utcnow() + timedelta(days=7)
            )
        else:
            empresa.periodo_trial_ate = datetime(2020, 1, 1)

        db.commit()
    finally:
        db.close()


def quantidade_reservas(ambiente):
    db = ambiente["Session"]()

    try:
        return (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.barbearia_slug == "tenant-booking"
            )
            .count()
        )
    finally:
        db.close()


@pytest.mark.parametrize(
    "assinatura",
    [
        "checkout_criado",
        "checkout_mercado_pago_criado",
    ],
)
def test_checkout_trial_valido_persiste_http(
    ambiente_booking_publico,
    monkeypatch,
    assinatura,
):
    ambiente = ambiente_booking_publico

    preparar_checkout(
        ambiente,
        monkeypatch,
        assinatura=assinatura,
        pagamento="pendente",
        trial_valido=True,
        bloqueio_admin=False,
    )

    assert quantidade_reservas(ambiente) == 0

    resposta = ambiente["client"].post(
        "/api/tenant-booking/agendar",
        json=payload_agendamento(
            ambiente["data"],
            "11:00",
        ),
    )

    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["codigo_publico"]
    assert quantidade_reservas(ambiente) == 1


@pytest.mark.parametrize(
    "nome,trial_valido,bloqueio_admin,pagamento",
    [
        ("trial_expirado", False, False, "pendente"),
        ("bloqueio_admin", True, True, "pendente"),
        ("pagamento_cancelado", True, False, "cancelado"),
    ],
)
def test_checkout_bloqueado_nao_persiste_http(
    ambiente_booking_publico,
    monkeypatch,
    nome,
    trial_valido,
    bloqueio_admin,
    pagamento,
):
    ambiente = ambiente_booking_publico

    preparar_checkout(
        ambiente,
        monkeypatch,
        assinatura="checkout_criado",
        pagamento=pagamento,
        trial_valido=trial_valido,
        bloqueio_admin=bloqueio_admin,
    )

    assert quantidade_reservas(ambiente) == 0

    resposta = ambiente["client"].post(
        "/api/tenant-booking/agendar",
        json=payload_agendamento(
            ambiente["data"],
            "11:00",
        ),
    )

    assert resposta.status_code == 402, (
        nome,
        resposta.status_code,
        resposta.text,
    )
    assert quantidade_reservas(ambiente) == 0
