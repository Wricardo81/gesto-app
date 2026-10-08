from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

ROUTER = (
    ROOT
    / "backend"
    / "routers"
    / "saas_router.py"
).read_text(
    encoding="utf-8"
)


def obter_bloco_ativacao():
    inicio = ROUTER.find(
        "def atualizar_ativacao_empresa_saas("
    )

    assert inicio >= 0

    fim = ROUTER.find(
        "\n\n@router.",
        inicio,
    )

    assert fim > inicio

    return ROUTER[inicio:fim]


def test_fluxo_manual_captura_estado_anterior():
    bloco = obter_bloco_ativacao()

    assert (
        "capturar_estado_assinatura("
        in bloco
    )

    assert (
        "estado_anterior_assinatura"
        in bloco
    )


def test_fluxo_manual_registra_cancelamento_e_reativacao():
    bloco = obter_bloco_ativacao()

    assert '"cancelamento_manual"' in bloco
    assert '"reativacao_manual"' in bloco


def test_fluxo_manual_identifica_origem():
    bloco = obter_bloco_ativacao()

    assert (
        'origem="saas_master"'
        in bloco
    )


def test_evento_fica_antes_do_commit():
    bloco = obter_bloco_ativacao()

    pos_evento = bloco.find(
        "registrar_evento_ciclo_vida_assinatura("
    )

    pos_commit = bloco.find(
        "db.commit()"
    )

    assert pos_evento >= 0
    assert pos_commit >= 0
    assert pos_evento < pos_commit


def test_regras_atuais_permanecem():
    bloco = obter_bloco_ativacao()

    assert (
        'barbearia.status_assinatura = "trial"'
        in bloco
    )

    assert (
        'barbearia.status_pagamento = "teste"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = "desativada"'
        in bloco
    )

    assert (
        'barbearia.status_pagamento = "cancelado"'
        in bloco
    )
