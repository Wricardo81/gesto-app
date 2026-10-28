import pytest

from services.recursos_plano_service import (
    RECURSO_COMISSOES_REPASSES,
    RECURSO_FINANCEIRO_DETALHADO,
    RECURSO_GESTAO_SERVICOS,
    RECURSO_RELATORIOS_FINANCEIROS,
    normalizar_plano_recursos,
    plano_permite_recurso,
)


@pytest.mark.parametrize(
    ("plano", "esperado"),
    [
        ("teste", False),
        ("essencial", False),
        ("profissional", True),
        ("empresa", True),
        ("mensal", False),
        ("trimestral", True),
        ("anual", True),
    ],
)
@pytest.mark.parametrize(
    "recurso",
    [
        RECURSO_COMISSOES_REPASSES,
        RECURSO_FINANCEIRO_DETALHADO,
        RECURSO_RELATORIOS_FINANCEIROS,
    ],
)
def test_recursos_financeiros_por_plano(
    plano,
    esperado,
    recurso,
):
    assert plano_permite_recurso(plano, recurso) is esperado


@pytest.mark.parametrize(
    "plano",
    [
        "teste",
        "essencial",
        "profissional",
        "empresa",
        "mensal",
        "trimestral",
        "anual",
    ],
)
def test_gestao_servicos_permitida(plano):
    assert plano_permite_recurso(
        plano,
        RECURSO_GESTAO_SERVICOS,
    )


@pytest.mark.parametrize(
    "plano",
    [
        None,
        "",
        "desconhecido",
        "teste_mp",
    ],
)
def test_plano_desconhecido_falha_fechado(plano):
    assert not plano_permite_recurso(
        plano,
        RECURSO_COMISSOES_REPASSES,
    )

    assert not plano_permite_recurso(
        plano,
        RECURSO_GESTAO_SERVICOS,
    )


def test_recurso_desconhecido_nao_e_permitido():
    assert not plano_permite_recurso(
        "empresa",
        "recurso_inexistente",
    )


def test_normalizacao_nao_confunde_ciclo_com_recurso():
    assert normalizar_plano_recursos(
        " TRIMESTRAL "
    ) == "profissional"

    assert normalizar_plano_recursos(
        "PROFISSIONAL"
    ) == "profissional"


def test_trial_do_profissional_usa_plano_escolhido():
    # O status trial e independente de plano_codigo.
    assert plano_permite_recurso(
        "profissional",
        RECURSO_COMISSOES_REPASSES,
    )
