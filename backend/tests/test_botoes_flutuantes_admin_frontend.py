from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

HTML = (
    ROOT
    / "frontend"
    / "admin.html"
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


def test_suporte_usa_svg_profissional():
    assert 'class="icone-suporte-admin"' in HTML
    assert 'viewBox="0 0 24 24"' in HTML

    assert (
        'class="suporte-admin-botao"'
        in HTML
    )


def test_comunicados_usa_sino_svg():
    assert (
        'class="icone-comunicados-admin"'
        in HTML
    )

    assert (
        'id="avisos-admin-contador"'
        in HTML
    )


def test_botoes_preservam_acessibilidade():
    assert (
        'aria-label="Abrir suporte"'
        in HTML
    )

    assert (
        'aria-label="Abrir avisos"'
        in HTML
    )

    assert (
        'aria-label="0 comunicados ativos"'
        in HTML
    )


def test_css_possui_design_dos_botoes():
    assert (
        "ADMIN FLOATING ACTIONS - ICONES PROFISSIONAIS"
        in CSS
    )

    assert ".icone-suporte-admin" in CSS
    assert ".icone-comunicados-admin" in CSS


def test_css_preserva_identidades_distintas():
    assert "#22c55e" in CSS
    assert "#64FFDA" in CSS


def test_css_trata_mobile():
    assert "@media (max-width: 640px)" in CSS

    assert (
        "@media (prefers-reduced-motion: reduce)"
        in CSS
    )
