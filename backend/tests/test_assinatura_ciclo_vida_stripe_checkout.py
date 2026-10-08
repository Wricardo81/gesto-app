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


def bloco_checkout():
    inicio = ROUTER.find(
        '    if tipo_evento == "checkout.session.completed":'
    )

    assert inicio >= 0

    fim = ROUTER.find(
        "\n    return {",
        inicio,
    )

    assert fim > inicio

    return ROUTER[inicio:fim]


def test_checkout_captura_estado_anterior():
    bloco = bloco_checkout()

    assert (
        "estado_anterior_checkout"
        in bloco
    )

    assert (
        "capturar_estado_assinatura("
        in bloco
    )


def test_checkout_registra_evento():
    bloco = bloco_checkout()

    assert (
        "registrar_evento_ciclo_vida_assinatura("
        in bloco
    )

    assert (
        'tipo_evento="checkout.session.completed"'
        in bloco
    )

    assert (
        'origem="stripe_checkout"'
        in bloco
    )


def test_checkout_evento_antes_commit():
    bloco = bloco_checkout()

    pos_evento = bloco.find(
        "registrar_evento_ciclo_vida_assinatura("
    )

    pos_commit = bloco.find(
        "db.commit()"
    )

    assert pos_evento >= 0
    assert pos_commit >= 0
    assert pos_evento < pos_commit


def test_checkout_preserva_estados_atuais():
    bloco = bloco_checkout()

    assert (
        'barbearia.status_pagamento = "em_dia"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = "ativa"'
        in bloco
    )

    assert (
        "barbearia.plano_ativo = True"
        in bloco
    )

    assert (
        'barbearia.status_pagamento = "pendente"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = "checkout_concluido"'
        in bloco
    )

    assert (
        "barbearia.plano_ativo = False"
        in bloco
    )


def test_checkout_preserva_protecao_empresa_desativada():
    bloco = bloco_checkout()

    assert (
        'status_assinatura_atual == "desativada"'
        in bloco
    )
