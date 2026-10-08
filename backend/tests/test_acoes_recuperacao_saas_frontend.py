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


def test_modal_recuperacao_existe():
    for marcador in [
        'id="modal-recuperacao-saas"',
        'id="recuperacao-empresa-id"',
        'id="recuperacao-canal"',
        'id="recuperacao-motivo"',
        'id="recuperacao-observacao"',
        'id="recuperacao-historico-saas"',
    ]:
        assert marcador in HTML


def test_modal_deixa_claro_que_nao_envia_mensagem():
    assert (
        "O registro n&atilde;o envia mensagem automaticamente."
        in HTML
    )


def test_card_de_risco_possui_acao():
    inicio = JS.find(
        "const prioridades = empresas.filter("
    )

    fim = JS.find(
        "function escaparHtmlRecuperacaoSaas(",
        inicio,
    )

    assert inicio >= 0
    assert fim > inicio

    bloco = JS[
        inicio:
        fim
    ]

    assert (
        "btn-retencao-recuperacao-saas"
        in bloco
    )

    assert (
        "abrirModalRecuperacaoSaas("
        in bloco
    )


def test_botao_so_nas_prioridades_alto_medio():
    inicio = JS.find(
        "const prioridades = empresas.filter("
    )

    fim = JS.find(
        "if (!prioridades.length)",
        inicio,
    )

    assert inicio >= 0
    assert fim > inicio

    bloco = JS[
        inicio:
        fim
    ]

    assert '"alto"' in bloco
    assert '"medio"' in bloco
    assert '"onboarding"' not in bloco


def test_frontend_usa_api_persistente_recuperacao():
    assert (
        "/api/saas/retencao/recuperacao"
        in JS
    )

    for marcador in [
        'method: "POST"',
        'method: "PATCH"',
        "carregarHistoricoRecuperacaoSaas(",
    ]:
        assert marcador in JS


def test_historico_permite_status_operacional():
    for valor in [
        "pendente",
        "em_andamento",
        "concluida",
        "sem_sucesso",
    ]:
        assert valor in JS


def test_conteudo_historico_e_escapado():
    assert (
        "function escaparHtmlRecuperacaoSaas("
        in JS
    )

    assert (
        "escaparHtmlRecuperacaoSaas("
        in JS
    )


def test_css_recuperacao_responsivo():
    assert (
        "/* FATIA 19D.3 - ACOES DE RECUPERACAO */"
        in CSS
    )

    assert (
        ".modal-recuperacao-saas-card"
        in CSS
    )

    assert (
        ".recuperacao-historico-item-saas"
        in CSS
    )

    assert (
        "@media (max-width: 720px)"
        in CSS
    )
