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


def bloco_saas():
    inicio = ROUTER.find(
        "def criar_checkout_mercado_pago_saas("
    )

    assert inicio >= 0

    fim = ROUTER.find(
        "\n\n@router.post(",
        inicio,
    )

    assert fim > inicio

    return ROUTER[inicio:fim]


def bloco_admin():
    inicio = ROUTER.find(
        "def criar_checkout_mercado_pago_admin("
    )

    assert inicio >= 0

    fim = ROUTER.find(
        '\n\n@router.post("/api/webhooks/mercado-pago")',
        inicio,
    )

    assert fim > inicio

    return ROUTER[inicio:fim]


def test_checkout_saas_captura_estado_anterior():
    bloco = bloco_saas()

    assert (
        "estado_anterior_checkout_mp_saas"
        in bloco
    )

    assert (
        "capturar_estado_assinatura("
        in bloco
    )


def test_checkout_saas_registra_evento():
    bloco = bloco_saas()

    assert (
        "registrar_evento_ciclo_vida_assinatura("
        in bloco
    )

    assert (
        'origem="mercado_pago_checkout_saas"'
        in bloco
    )


def test_checkout_saas_evento_antes_commit():
    bloco = bloco_saas()

    assert (
        bloco.find(
            "registrar_evento_ciclo_vida_assinatura("
        )
        < bloco.find(
            "db.commit()"
        )
    )


def test_checkout_admin_captura_estado_anterior():
    bloco = bloco_admin()

    assert (
        "estado_anterior_checkout_mp_admin"
        in bloco
    )

    assert (
        "capturar_estado_assinatura("
        in bloco
    )


def test_checkout_admin_registra_evento():
    bloco = bloco_admin()

    assert (
        "registrar_evento_ciclo_vida_assinatura("
        in bloco
    )

    assert (
        'origem="mercado_pago_checkout_admin"'
        in bloco
    )


def test_checkout_admin_evento_antes_commit():
    bloco = bloco_admin()

    assert (
        bloco.find(
            "registrar_evento_ciclo_vida_assinatura("
        )
        < bloco.find(
            "db.commit()"
        )
    )


def test_checkout_admin_preserva_protecao_desativada():
    bloco = bloco_admin()

    assert (
        'status_assinatura == "desativada"'
        in bloco
    )


def test_checkouts_preservam_transicao_atual():
    for bloco in [
        bloco_saas(),
        bloco_admin(),
    ]:
        assert (
            'barbearia.status_assinatura = '
            '"checkout_mercado_pago_criado"'
            in bloco
        )

        assert (
            'barbearia.status_pagamento = "pendente"'
            in bloco
        )

        assert (
            "barbearia.plano_ativo = False"
            in bloco
        )
