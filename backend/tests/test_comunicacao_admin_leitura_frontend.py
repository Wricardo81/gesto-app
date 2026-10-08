from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

JS = (
    ROOT
    / "frontend"
    / "js"
    / "admin.js"
).read_text(
    encoding="utf-8"
)

CSS = (
    ROOT
    / "frontend"
    / "css"
    / "admin.css"
).read_text(
    encoding="utf-8"
)


def test_card_exibe_estado_novo_ou_lido():
    assert (
        'class="aviso-admin-status-leitura'
        in JS
    )

    assert '"Novo"' in JS
    assert '"Lido"' in JS


def test_contador_considera_apenas_nao_lidos():
    assert (
        "const quantidadeNaoLidos"
        in JS
    )

    assert (
        "(aviso) => aviso.lido !== true"
        in JS
    )

    assert (
        "comunicados n?o lidos"
        in JS
    )


def test_badge_some_quando_nao_ha_nao_lidos():
    assert (
        'quantidadeNaoLidos > 0'
        in JS
    )

    assert (
        '? "inline-flex"'
        in JS
    )

    assert (
        ': "none"'
        in JS
    )


def test_abrir_inbox_marca_comunicados_como_lidos():
    assert (
        "async function alternarCaixaAvisosAdmin()"
        in JS
    )

    assert (
        "await marcarAvisosAdminComoLidos()"
        in JS
    )


def test_frontend_chama_endpoint_de_leitura():
    assert (
        "/admin/avisos/${aviso.id}/ler"
        in JS
    )

    assert (
        'method: "POST"'
        in JS
    )


def test_leitura_atualiza_cache_sem_dispensar():
    assert (
        "leiturasConfirmadas"
        in JS
    )

    assert (
        "lido: true"
        in JS
    )

    assert (
        "lido_em:"
        in JS
    )


def test_css_possui_estados_de_leitura():
    assert (
        "COMUNICACOES ADMIN 18D.2C - ESTADO DE LEITURA"
        in CSS
    )

    assert (
        ".aviso-admin-status-leitura.nao-lido"
        in CSS
    )

    assert (
        ".aviso-admin-status-leitura.lido"
        in CSS
    )
