from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

HTML = (
    ROOT
    / "frontend"
    / "saas.html"
).read_text(
    encoding="utf-8"
)

JS = (
    ROOT
    / "frontend"
    / "js"
    / "saas.js"
).read_text(
    encoding="utf-8"
)

CSS = (
    ROOT
    / "frontend"
    / "css"
    / "saas.css"
).read_text(
    encoding="utf-8"
)


def test_dashboard_possui_bloco_retencao():
    assert 'id="retencao-risco-saas"' in HTML

    for elemento in [
        "retencao-risco-alto-saas",
        "retencao-risco-medio-saas",
        "retencao-onboarding-saas",
        "retencao-dados-saas",
        "retencao-risco-lista-saas",
    ]:
        assert elemento in HTML


def test_frontend_chama_api_real_de_risco():
    assert (
        '"/api/saas/retencao/risco"'
        in JS
    )

    assert (
        "async function carregarRiscoRetencaoSaas()"
        in JS
    )


def test_dashboard_carrega_retencao_com_metricas():
    inicio = JS.find(
        'if (secaoId === "secao-saas-dashboard")'
    )

    assert inicio >= 0

    bloco = JS[
        inicio:
        inicio + 700
    ]

    assert (
        "await carregarMetricasDashboardSaas();"
        in bloco
    )

    assert (
        "await carregarRiscoRetencaoSaas();"
        in bloco
    )


def test_onboarding_nao_aparece_na_lista_de_risco():
    inicio = JS.find(
        "const prioridades = empresas.filter("
    )

    assert inicio >= 0

    fim = JS.find(
        "if (!prioridades.length)",
        inicio,
    )

    assert fim > inicio

    bloco = JS[inicio:fim]

    assert '"alto"' in bloco
    assert '"medio"' in bloco

    assert (
        "empresa.classificacao_geral"
        in bloco
    )

    assert '"onboarding"' not in bloco


def test_interface_expoe_dimensoes_explicaveis():
    for texto in [
        "Financeiro:",
        "Uso:",
        "criados_30d",
    ]:
        assert texto in JS


def test_css_retencao_e_responsivo():
    assert (
        "/* FATIA 19B.5 - RETENCAO E RISCO */"
        in CSS
    )

    assert (
        ".retencao-risco-metricas-saas"
        in CSS
    )

    assert (
        "@media (max-width: 1050px)"
        in CSS
    )

    assert (
        "@media (max-width: 720px)"
        in CSS
    )


def test_html_nao_cria_nova_tab_desnecessaria():
    assert (
        'data-secao="secao-saas-retencao"'
        not in HTML
    )
