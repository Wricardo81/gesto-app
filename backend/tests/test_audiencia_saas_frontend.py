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


def test_saas_possui_aba_e_secao_audiencia():
    assert 'data-secao="secao-saas-audiencia"' in HTML
    assert 'id="secao-saas-audiencia"' in HTML


def test_saas_audiencia_possui_resumo_e_filtros():
    ids = [
        "audiencia-total-saas",
        "audiencia-ativos-saas",
        "audiencia-pendentes-saas",
        "audiencia-revogados-saas",
        "audiencia-busca-saas",
        "audiencia-status-saas",
        "lista-audiencia-saas",
    ]

    for identificador in ids:
        assert f'id="{identificador}"' in HTML


def test_saas_audiencia_consulta_api_correta():
    assert (
        '"/api/saas/audiencia"'
        in JS
    )

    assert (
        "async function carregarAudienciaSaas()"
        in JS
    )


def test_saas_audiencia_usa_lazy_loading():
    assert (
        'secaoId === "secao-saas-audiencia"'
        in JS
    )

    assert (
        "await carregarAudienciaSaas();"
        in JS
    )


def test_saas_audiencia_mostra_tres_canais():
    assert '"E-mail"' in JS
    assert '"WhatsApp"' in JS
    assert '"Produto"' in JS

    assert "item.aceita_email" in JS
    assert "item.aceita_whatsapp" in JS

    assert (
        "item.aceita_comunicacoes_produto"
        in JS
    )


def test_saas_audiencia_tem_responsividade_propria():
    assert (
        "SAAS V2 - AUDIENCIA FATIA 17C.3A"
        in CSS
    )

    assert ".audiencia-v2-lista" in CSS
    assert "@media (max-width: 560px)" in CSS
