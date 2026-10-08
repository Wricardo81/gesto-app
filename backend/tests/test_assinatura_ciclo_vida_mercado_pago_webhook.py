from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

ROUTER = (
    ROOT
    / "backend"
    / "routers"
    / "mercado_pago_router.py"
).read_text(
    encoding="utf-8"
)


def bloco_webhook():
    inicio = ROUTER.find(
        "async def webhook_mercado_pago("
    )

    assert inicio >= 0

    fim = ROUTER.find(
        "\n\n@router.",
        inicio + 1,
    )

    if fim == -1:
        fim = len(ROUTER)

    return ROUTER[inicio:fim]


def test_webhook_captura_estado_anterior():
    bloco = bloco_webhook()

    assert (
        "estado_anterior_webhook_mp"
        in bloco
    )

    assert (
        "capturar_estado_assinatura("
        in bloco
    )


def test_webhook_registra_evento_ciclo_vida():
    bloco = bloco_webhook()

    assert (
        "registrar_evento_ciclo_vida_assinatura("
        in bloco
    )

    assert (
        'origem="mercado_pago_webhook"'
        in bloco
    )


def test_webhook_tipo_evento_reflete_status_mp():
    bloco = bloco_webhook()

    assert (
        'f"mercado_pago_payment_{status}"'
        in bloco
    )

    assert (
        '"mercado_pago_payment_desconhecido"'
        in bloco
    )


def test_webhook_evento_antes_commit():
    bloco = bloco_webhook()

    pos_evento = bloco.find(
        "registrar_evento_ciclo_vida_assinatura("
    )

    pos_commit = bloco.find(
        "db.commit()"
    )

    assert pos_evento >= 0
    assert pos_commit >= 0
    assert pos_evento < pos_commit


def test_webhook_preserva_status_tratados():
    bloco = bloco_webhook()

    for status in [
        '"approved"',
        '"pending"',
        '"in_process"',
        '"rejected"',
        '"cancelled"',
        '"refunded"',
        '"charged_back"',
    ]:
        assert status in bloco


def test_webhook_preserva_aprovacao():
    bloco = bloco_webhook()

    assert (
        'barbearia.status_pagamento = "em_dia"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = '
        '"mercado_pago_aprovado"'
        in bloco
    )

    assert (
        "barbearia.plano_ativo = True"
        in bloco
    )


def test_webhook_preserva_pendencia():
    bloco = bloco_webhook()

    assert (
        'barbearia.status_pagamento = "pendente"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = '
        '"mercado_pago_pendente"'
        in bloco
    )


def test_webhook_preserva_cancelamentos():
    bloco = bloco_webhook()

    assert (
        'barbearia.status_pagamento = "cancelado"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = '
        'f"mercado_pago_{status}"'
        in bloco
    )


def test_webhook_preserva_protecao_saas_master():
    bloco = bloco_webhook()

    assert (
        'status_assinatura_atual == "desativada"'
        in bloco
    )

    assert (
        "Empresa desativada manualmente pelo SaaS Master."
        in bloco
    )


def test_webhook_registra_payment_id_como_referencia():
    bloco = bloco_webhook()

    assert (
        "referencia_externa=str(payment_id)"
        in bloco
    )
