from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

CSS = (
    ROOT
    / "frontend"
    / "css"
    / "saas.css"
).read_text(
    encoding="utf-8"
)


def test_dashboard_possui_layout_v3():
    assert (
        "DASHBOARD SAAS V3 - HIERARQUIA VISUAL"
        in CSS
    )


def test_resumo_executivo_usa_grid_de_12_colunas():
    assert (
        "grid-template-columns: repeat(12, minmax(0, 1fr));"
        in CSS
    )

    assert (
        "> .card-metrica-saas"
        in CSS
    )

    assert "grid-column: span 3;" in CSS


def test_desempenho_remove_metricas_repetidas():
    assert (
        "> .metrica-saas-card:nth-child(1)"
        in CSS
    )

    assert (
        "> .metrica-saas-card:nth-child(2)"
        in CSS
    )


def test_desempenho_tem_grid_de_tres_colunas():
    assert (
        "grid-template-columns: repeat(3, minmax(0, 1fr));"
        in CSS
    )


def test_resumo_empresa_ocupa_largura_total():
    assert (
        "> .painel-tabela-saas"
        in CSS
    )

    assert "grid-column: 1 / -1;" in CSS


def test_alertas_e_ranking_formam_duas_colunas():
    assert (
        "> .grid-operacional-saas"
        in CSS
    )

    assert (
        "grid-template-columns: repeat(2, minmax(0, 1fr));"
        in CSS
    )


def test_dashboard_mobile_tem_fluxo_vertical():
    assert "@media (max-width: 720px)" in CSS

    assert (
        ".dashboard-saas-v2-resumo"
        in CSS
    )

    assert (
        ".metricas-dashboard-saas"
        in CSS
    )

    assert (
        "grid-template-columns: 1fr;"
        in CSS
    )


def test_exportacoes_mobile_tem_layout_controlado():
    assert "@media (max-width: 460px)" in CSS

    assert (
        "> .acoes-relatorios-saas"
        in CSS
    )
