from pathlib import Path


RAIZ = Path(__file__).resolve().parents[2]

HTML = (
    RAIZ / "frontend" / "saas.html"
).read_text(encoding="utf-8")

JS = (
    RAIZ / "frontend" / "js" / "saas.js"
).read_text(encoding="utf-8")

CSS = (
    RAIZ / "frontend" / "css" / "saas.css"
).read_text(encoding="utf-8")


def test_modal_de_consentimento_existe():
    assert (
        'id="modal-audiencia-consentimento-saas"'
        in HTML
    )

    assert (
        'id="form-audiencia-consentimento-saas"'
        in HTML
    )

    assert (
        'id="audiencia-modal-empresa-id"'
        in HTML
    )


def test_modal_possui_tres_canais():
    assert 'id="audiencia-modal-email"' in HTML
    assert 'id="audiencia-modal-whatsapp"' in HTML
    assert 'id="audiencia-modal-produto"' in HTML


def test_origem_da_decisao_e_obrigatoria():
    assert 'id="audiencia-modal-origem"' in HTML

    trecho = HTML.split(
        'id="audiencia-modal-origem"',
        1,
    )[1][:250]

    assert "required" in trecho


def test_card_possui_acao_de_gerenciamento():
    assert (
        "abrirModalAudienciaConsentimentoSaas("
        in JS
    )

    assert (
        "Gerenciar consentimento"
        in JS
    )


def test_frontend_envia_put_para_api_audiencia():
    assert (
        "`/api/saas/audiencia/${barbeariaId}`"
        in JS
    )

    assert 'method: "PUT"' in JS

    assert "aceita_email:" in JS
    assert "aceita_whatsapp:" in JS

    assert (
        "aceita_comunicacoes_produto:"
        in JS
    )

    assert "consentimento_origem:" in JS


def test_revogacao_total_exige_confirmacao():
    assert (
        "const revogacaoTotal"
        in JS
    )

    assert (
        "Deseja registrar a revogacao?"
        in JS
    )


def test_salvamento_atualiza_cache_local():
    assert (
        "audienciaSaasCache[indice] = atualizado"
        in JS
    )

    assert (
        "atualizarResumoAudienciaSaas("
        in JS
    )

    assert "renderizarAudienciaSaas();" in JS


def test_modal_tem_css_responsivo():
    assert (
        "SAAS V2 - AUDIENCIA FATIA 17C.3B"
        in CSS
    )

    assert ".modal-audiencia-consentimento" in CSS
    assert ".audiencia-modal-opcao" in CSS
    assert ".audiencia-v2-gerenciar" in CSS

def test_modal_consentimento_possui_scroll_interno():
    assert (
        "AUDIENCIA 17C.3B - SCROLL DO MODAL"
        in CSS
    )

    assert (
        "max-height: calc(100dvh - 56px)"
        in CSS
    )

    assert "overflow-y: auto" in CSS

    assert (
        "overscroll-behavior: contain"
        in CSS
    )

    assert (
        "max-height: min(82dvh, 760px)"
        in CSS
    )
