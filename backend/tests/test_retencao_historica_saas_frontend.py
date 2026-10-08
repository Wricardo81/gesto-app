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


def test_historico_fica_dentro_do_bloco_saude_da_base():
    inicio_saude = HTML.find(
        'id="retencao-risco-saas"'
    )

    inicio_historico = HTML.find(
        'id="retencao-historico-saas"'
    )

    fim_saude = HTML.find(
        "</section>",
        inicio_historico,
    )

    assert inicio_saude >= 0
    assert inicio_historico > inicio_saude
    assert fim_saude > inicio_historico


def test_historico_expoe_indicadores():
    for elemento in [
        "retencao-historico-status-saas",
        "retencao-historico-taxa-saas",
        "retencao-historico-churn-saas",
        "retencao-historico-coorte-saas",
        "retencao-historico-formacao-saas",
        "retencao-historico-explicacao-saas",
    ]:
        assert elemento in HTML


def test_frontend_chama_api_historica():
    assert (
        '"/api/saas/retencao/metricas-historicas"'
        in JS
    )

    assert (
        "async function carregarRetencaoHistoricaSaas()"
        in JS
    )


def test_loader_de_risco_carrega_historico():
    inicio = JS.find(
        "async function carregarRiscoRetencaoSaas()"
    )

    fim = JS.find(
        "async function carregarMetricasDashboardSaas()",
        inicio,
    )

    assert inicio >= 0
    assert fim > inicio

    bloco = JS[
        inicio:
        fim
    ]

    assert (
        "renderizarRiscoRetencaoSaas("
        in bloco
    )

    assert (
        "await carregarRetencaoHistoricaSaas();"
        in bloco
    )


def test_janela_em_formacao_nao_exibe_percentual_inventado():
    inicio = JS.find(
        "function renderizarRetencaoHistoricaSaas("
    )

    fim = JS.find(
        "function definirLoadingRetencaoHistoricaSaas(",
        inicio,
    )

    assert inicio >= 0
    assert fim > inicio

    bloco = JS[
        inicio:
        fim
    ]

    assert (
        'estado === "janela_em_formacao"'
        in bloco
    )

    assert (
        "dados?.taxa_retencao_pct"
        in bloco
    )

    assert (
        "dados?.taxa_churn_pct"
        in bloco
    )

    assert (
        'return "--";'
        in JS
    )


def test_estado_observavel_mostra_eventos_reais():
    assert (
        'estado === "observavel"'
        in JS
    )

    assert (
        "cancelamentos_observados"
        in JS
    )

    assert (
        "reativacoes_observadas"
        in JS
    )


def test_css_historico_responsivo():
    assert (
        "/* FATIA 19C.5 - RETENCAO HISTORICA */"
        in CSS
    )

    assert (
        ".retencao-historico-grid-saas"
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


def test_nao_cria_nova_aba_para_historico():
    assert (
        'data-secao="secao-saas-retencao-historica"'
        not in HTML
    )
