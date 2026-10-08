from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

HTML = (
    ROOT / "frontend" / "agendamento.html"
).read_text(encoding="utf-8")

PWA_JS = (
    ROOT / "frontend" / "js" / "pwa.js"
).read_text(encoding="utf-8")

PWA_CSS = (
    ROOT / "frontend" / "css" / "pwa.css"
).read_text(encoding="utf-8")

AGENDAMENTO_CSS = (
    ROOT / "frontend" / "css" / "agendamento.css"
).read_text(encoding="utf-8")


def test_agendamento_publico_tem_cta_instalacao_pwa():
    assert 'id="btn-instalar-pwa-agendamento"' in HTML
    assert "data-pwa-install" in HTML
    assert "Instalar app" in HTML


def test_agendamento_publico_usa_manifest_cliente():
    assert "manifest-cliente.webmanifest" in HTML


def test_pwa_tem_fluxo_real_de_instalacao():
    assert '"beforeinstallprompt"' in PWA_JS
    assert "window.bitsAgendaInstallPrompt" in PWA_JS
    assert "promptInstalacao.prompt()" in PWA_JS
    assert '"[data-pwa-install]"' in PWA_JS


def test_cta_some_quando_pwa_esta_instalado():
    assert "html.pwa-instalado [data-pwa-install]" in PWA_CSS
    assert "@media (display-mode: standalone)" in PWA_CSS


def test_cta_publico_tem_estilo_responsivo():
    assert ".agendamento-pwa-install.btn-pwa-install" in AGENDAMENTO_CSS
    assert "@media (max-width: 560px)" in AGENDAMENTO_CSS
