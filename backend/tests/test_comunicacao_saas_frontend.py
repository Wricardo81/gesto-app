from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

HTML = (
    ROOT
    / "frontend"
    / "saas.html"
).read_text(encoding="utf-8")

JS = (
    ROOT
    / "frontend"
    / "js"
    / "saas.js"
).read_text(encoding="utf-8")

CSS = (
    ROOT
    / "frontend"
    / "css"
    / "saas.css"
).read_text(encoding="utf-8")


def test_formulario_possui_prioridade():
    assert 'id="aviso-prioridade"' in HTML

    assert 'value="normal"' in HTML
    assert 'value="alta"' in HTML
    assert 'value="critica"' in HTML


def test_formulario_possui_segmentacao():
    assert (
        'id="aviso-segmentacao-audiencia"'
        in HTML
    )

    assert 'value="sem_segmentacao"' in HTML
    assert 'value="produto"' in HTML

    assert (
        "respeita o consentimento"
        in HTML
    )


def test_js_captura_novos_campos():
    assert (
        'getElementById("aviso-prioridade")'
        in JS
    )

    assert (
        'getElementById("aviso-segmentacao-audiencia")'
        in JS
    )


def test_payload_envia_prioridade_e_segmentacao():
    assert (
        "prioridade,"
        in JS
    )

    assert (
        "segmentacao_audiencia: "
        "segmentacaoAudiencia"
        in JS
    )


def test_cards_exibem_prioridade_e_audiencia():
    assert (
        "function traduzirPrioridadeAvisoSaas("
        in JS
    )

    assert (
        "function traduzirSegmentacaoAvisoSaas("
        in JS
    )

    assert (
        "prioridade-${aviso.prioridade"
        in JS
    )

    assert (
        "segmentacao-${aviso.segmentacao_audiencia"
        in JS
    )


def test_frontend_preserva_defaults_legados():
    assert (
        'aviso.prioridade || "normal"'
        in JS
    )

    assert (
        'aviso.segmentacao_audiencia'
        in JS
    )

    assert (
        '|| "sem_segmentacao"'
        in JS
    )


def test_css_possui_destaques_e_responsividade():
    assert (
        "COMUNICACAO 18C.1 - PRIORIDADE E AUDIENCIA"
        in CSS
    )

    assert ".prioridade-alta" in CSS
    assert ".prioridade-critica" in CSS
    assert ".segmentacao-produto" in CSS

    assert "@media (max-width: 560px)" in CSS

    assert (
        "#secao-saas-avisos"
        in CSS
    )
