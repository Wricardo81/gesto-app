import pytest

from services.planos_service import (
    listar_periodicidades_assinatura,
    obter_plano_assinatura,
)


@pytest.mark.parametrize(
    (
        "periodicidade",
        "meses",
        "valor_total",
        "valor_mensal_equivalente",
        "desconto_percentual",
        "stripe_env",
    ),
    [
        (
            "mensal",
            1,
            129.00,
            129.00,
            0,
            "stripe_price_profissional",
        ),
        (
            "trimestral",
            3,
            367.65,
            122.55,
            5,
            "stripe_price_profissional_trimestral",
        ),
        (
            "semestral",
            6,
            696.60,
            116.10,
            10,
            "stripe_price_profissional_semestral",
        ),
        (
            "anual",
            12,
            1315.80,
            109.65,
            15,
            "stripe_price_profissional_anual",
        ),
    ],
)
def test_profissional_suporta_todos_os_ciclos(
    periodicidade,
    meses,
    valor_total,
    valor_mensal_equivalente,
    desconto_percentual,
    stripe_env,
):
    plano = obter_plano_assinatura(
        "profissional",
        periodicidade,
    )

    assert plano.codigo == "profissional"
    assert plano.periodicidade == periodicidade
    assert plano.meses == meses
    assert plano.valor_mensal_equivalente == valor_mensal_equivalente
    assert plano.valor_total == valor_total
    assert plano.desconto_percentual == desconto_percentual
    assert plano.stripe_price_env == stripe_env


def test_essencial_semestral_preserva_identidade_do_plano():
    plano = obter_plano_assinatura(
        "essencial",
        "semestral",
    )

    assert plano.codigo == "essencial"
    assert plano.nome == "Plano Essencial"
    assert plano.periodicidade == "semestral"
    assert plano.meses == 6
    assert plano.valor_total == 318.60


def test_empresa_anual_preserva_identidade_do_plano():
    plano = obter_plano_assinatura(
        "empresa",
        "anual",
    )

    assert plano.codigo == "empresa"
    assert plano.periodicidade == "anual"
    assert plano.meses == 12
    assert plano.valor_total == 3049.80


def test_plano_canonico_sem_periodicidade_continua_mensal():
    plano = obter_plano_assinatura(
        "profissional"
    )

    assert plano.codigo == "profissional"
    assert plano.periodicidade == "mensal"
    assert plano.valor_total == 129.00
    assert (
        plano.stripe_price_env
        == "stripe_price_profissional"
    )


@pytest.mark.parametrize(
    ("codigo_legado", "codigo_esperado"),
    [
        ("mensal", "essencial"),
        ("trimestral", "profissional"),
        ("anual", "empresa"),
    ],
)
def test_aliases_antigos_continuam_compativeis(
    codigo_legado,
    codigo_esperado,
):
    plano = obter_plano_assinatura(
        codigo_legado
    )

    assert plano.codigo == codigo_esperado
    assert plano.periodicidade == "mensal"


def test_periodicidades_disponiveis_incluem_semestral():
    periodicidades = listar_periodicidades_assinatura()

    codigos = [
        item["codigo"]
        for item in periodicidades
    ]

    assert codigos == [
        "mensal",
        "trimestral",
        "semestral",
        "anual",
    ]


def test_periodicidade_invalida_e_rejeitada():
    with pytest.raises(
        ValueError,
        match="Periodicidade",
    ):
        obter_plano_assinatura(
            "essencial",
            "quinzenal",
        )


def test_plano_invalido_continua_rejeitado():
    with pytest.raises(
        ValueError,
        match="Plano",
    ):
        obter_plano_assinatura(
            "inexistente",
            "mensal",
        )


def test_plano_tecnico_mercado_pago_permanece_compativel():
    plano = obter_plano_assinatura(
        "teste_mp"
    )

    assert plano.codigo == "teste_mp"
    assert plano.periodicidade == "teste"
    assert plano.valor_total == 1.00