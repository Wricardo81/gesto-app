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


def test_inbox_traduz_prioridade():
    assert (
        "function traduzirPrioridadeAvisoAdmin("
        in JS
    )

    assert 'alta: "Alta"' in JS
    assert 'critica: "Critica"' in JS


def test_inbox_traduz_segmentacao():
    assert (
        "function traduzirSegmentacaoAvisoAdmin("
        in JS
    )

    assert (
        'produto: "Produto e novidades"'
        in JS
    )

    assert (
        'sem_segmentacao: "Operacional"'
        in JS
    )


def test_card_exibe_metadados_da_comunicacao():
    assert "aviso-admin-card-meta" in JS

    assert (
        "traduzirPrioridadeAvisoAdmin("
        in JS
    )

    assert (
        "traduzirSegmentacaoAvisoAdmin("
        in JS
    )

    assert "aviso.criado_em" in JS
    assert "aviso.fixado" in JS


def test_card_preserva_dispensa_existente():
    assert (
        "dispensarAvisoAdmin(${aviso.id})"
        in JS
    )

    assert (
        'title="Dispensar comunicado"'
        in JS
    )


def test_contador_agora_usa_estado_real_de_leitura():
    assert (
        "quantidadeNaoLidos"
        in JS
    )

    assert (
        "comunicados n?o lidos"
        in JS
    )


def test_css_possui_prioridades():
    assert (
        "COMUNICACOES ADMIN 18D.1 - INBOX"
        in CSS
    )

    assert ".prioridade-alta" in CSS
    assert ".prioridade-critica" in CSS


def test_css_possui_segmentacao_produto():
    assert (
        ".segmentacao-produto"
        in CSS
    )


def test_inbox_mobile_e_responsiva():
    assert "@media (max-width: 640px)" in CSS

    assert ".avisos-admin-caixa" in CSS
    assert "70dvh" in CSS
