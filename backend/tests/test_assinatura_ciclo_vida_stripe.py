from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

ROUTER = (
    ROOT
    / "backend"
    / "routers"
    / "assinatura_stripe_router.py"
).read_text(
    encoding="utf-8"
)


def bloco_assinatura():
    inicio = ROUTER.find(
        "def atualizar_barbearia_por_assinatura("
    )

    fim = ROUTER.find(
        "\n\ndef atualizar_barbearia_por_invoice(",
        inicio,
    )

    assert inicio >= 0
    assert fim > inicio

    return ROUTER[inicio:fim]


def bloco_invoice():
    inicio = ROUTER.find(
        "def atualizar_barbearia_por_invoice("
    )

    fim = ROUTER.find(
        '\n\n@router.post("/api/webhooks/stripe")',
        inicio,
    )

    assert inicio >= 0
    assert fim > inicio

    return ROUTER[inicio:fim]


def test_subscription_captura_estado_anterior():
    bloco = bloco_assinatura()

    assert (
        "capturar_estado_assinatura("
        in bloco
    )


def test_subscription_registra_evento_stripe():
    bloco = bloco_assinatura()

    assert (
        "registrar_evento_ciclo_vida_assinatura("
        in bloco
    )

    assert (
        'origem="stripe_subscription"'
        in bloco
    )


def test_subscription_evento_antes_commit():
    bloco = bloco_assinatura()

    assert (
        bloco.find(
            "registrar_evento_ciclo_vida_assinatura("
        )
        < bloco.find("db.commit()")
    )


def test_invoice_captura_estado_anterior():
    bloco = bloco_invoice()

    assert (
        "capturar_estado_assinatura("
        in bloco
    )


def test_invoice_registra_evento_stripe():
    bloco = bloco_invoice()

    assert (
        "registrar_evento_ciclo_vida_assinatura("
        in bloco
    )

    assert (
        'origem="stripe_invoice"'
        in bloco
    )


def test_invoice_evento_antes_commit():
    bloco = bloco_invoice()

    assert (
        bloco.find(
            "registrar_evento_ciclo_vida_assinatura("
        )
        < bloco.find("db.commit()")
    )


def test_webhook_repassa_tipo_real():
    assert (
        ROUTER.count(
            "tipo_evento_stripe=tipo_evento"
        )
        >= 2
    )


def test_empresa_desativada_continua_protegida():
    assert (
        ROUTER.count(
            'status_assinatura_atual == "desativada"'
        )
        >= 3
    )
