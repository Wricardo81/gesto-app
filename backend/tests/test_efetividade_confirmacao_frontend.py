from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

HTML = (
    ROOT / "frontend" / "admin.html"
).read_text(encoding="utf-8")

JS = (
    ROOT / "frontend" / "js" / "admin.js"
).read_text(encoding="utf-8")

CSS = (
    ROOT / "frontend" / "css" / "admin.css"
).read_text(encoding="utf-8")


def test_agenda_exibe_bloco_efetividade_confirmacao():
    assert 'id="agenda-efetividade-confirmacao"' in HTML
    assert 'id="agenda-efetividade-contatados"' in HTML
    assert 'id="agenda-efetividade-confirmaram"' in HTML
    assert 'id="agenda-efetividade-aguardando"' in HTML
    assert 'id="agenda-efetividade-taxa"' in HTML


def test_agenda_preenche_metricas_efetividade_do_backend():
    assert "resumo.solicitacoes_confirmacao" in JS
    assert "resumo.confirmacoes_apos_solicitacao" in JS
    assert "resumo.aguardando_apos_solicitacao" in JS
    assert "resumo.taxa_confirmacao_apos_solicitacao" in JS


def test_agenda_formata_taxa_efetividade_com_percentual():
    assert "taxaEfetividadeConfirmacao.toFixed(1)" in JS
    assert 'replace(".", ",")' in JS


def test_agenda_efetividade_possui_responsividade():
    assert ".agenda-efetividade-confirmacao" in CSS
    assert ".agenda-efetividade-metricas" in CSS
    assert "@media (max-width: 780px)" in CSS
