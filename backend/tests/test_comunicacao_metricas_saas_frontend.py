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


def test_html_exibe_metricas_da_comunicacao():
    for identificador in [
        "metricas-comunicacao-saas",
        "comunicacao-total-saas",
        "comunicacao-ativos-saas",
        "comunicacao-leituras-saas",
        "comunicacao-dispensas-saas",
    ]:
        assert (
            f'id="{identificador}"'
            in HTML
        )


def test_html_exibe_metricas_secundarias():
    for identificador in [
        "comunicacao-com-leitura-saas",
        "comunicacao-com-dispensa-saas",
        "comunicacao-produto-saas",
        "comunicacao-criticos-saas",
    ]:
        assert (
            f'id="{identificador}"'
            in HTML
        )


def test_js_carrega_endpoint_de_metricas():
    assert (
        '"/api/saas/avisos/metricas"'
        in JS
    )

    assert (
        "async function carregarMetricasComunicacaoSaas()"
        in JS
    )

    bloco = JS.split(
        "async function carregarMetricasComunicacaoSaas()",
        1,
    )[1].split(
        "function traduzirPrioridadeAvisoSaas",
        1,
    )[0]

    assert "saasRequest(" in bloco
    assert "apiRequest(" not in bloco

    bloco = JS.split(
        "async function carregarMetricasComunicacaoSaas()",
        1,
    )[1].split(
        "function traduzirPrioridadeAvisoSaas",
        1,
    )[0]

    assert "saasRequest(" in bloco
    assert "apiRequest(" not in bloco


def test_js_renderiza_metricas_reais():
    assert (
        "dados.total_comunicados"
        in JS
    )

    assert (
        "dados.leituras_registradas"
        in JS
    )

    assert (
        "dados.dispensas_registradas"
        in JS
    )


def test_js_nao_calcula_taxa_falsa():
    assert (
        "taxa_leitura_disponivel === false"
        in JS
    )

    assert (
        "taxa_leitura_motivo"
        in JS
    )


def test_css_possui_layout_responsivo():
    assert (
        "COMUNICACAO 18E.2 - METRICAS"
        in CSS
    )

    assert (
        ".metricas-comunicacao-saas"
        in CSS
    )

    assert (
        "@media (max-width: 560px)"
        in CSS
    )
