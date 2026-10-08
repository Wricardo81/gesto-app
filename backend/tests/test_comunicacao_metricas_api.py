from pathlib import Path

from routers.aviso_router import router


ROOT = Path(__file__).resolve().parents[2]

ROUTER_SOURCE = (
    ROOT
    / "backend"
    / "routers"
    / "aviso_router.py"
).read_text(
    encoding="utf-8"
)


def test_router_expoe_metricas_saas():
    rotas = {
        (
            rota.path,
            tuple(
                sorted(
                    rota.methods or []
                )
            ),
        )
        for rota in router.routes
    }

    assert (
        (
            "/api/saas/avisos/metricas",
            ("GET",),
        )
        in rotas
    )


def test_metricas_possuem_contagens_objetivas():
    for campo in [
        '"total_comunicados"',
        '"ativos"',
        '"inativos"',
        '"leituras_registradas"',
        '"dispensas_registradas"',
        '"comunicados_com_leitura"',
        '"comunicados_com_dispensa"',
    ]:
        assert campo in ROUTER_SOURCE


def test_metricas_possuem_distribuicao_por_prioridade():
    assert (
        '"por_prioridade"'
        in ROUTER_SOURCE
    )

    assert (
        '"normal": por_prioridade.get('
        in ROUTER_SOURCE
    )

    assert (
        '"alta": por_prioridade.get('
        in ROUTER_SOURCE
    )

    assert (
        '"critica": por_prioridade.get('
        in ROUTER_SOURCE
    )


def test_metricas_possuem_distribuicao_por_segmentacao():
    assert (
        '"por_segmentacao"'
        in ROUTER_SOURCE
    )

    assert (
        '"sem_segmentacao":'
        in ROUTER_SOURCE
    )

    assert (
        '"produto":'
        in ROUTER_SOURCE
    )


def test_api_nao_inventa_taxa_de_leitura():
    assert (
        '"taxa_leitura_audiencia": None'
        in ROUTER_SOURCE
    )

    assert (
        '"taxa_leitura_disponivel": False'
        in ROUTER_SOURCE
    )

    assert (
        "entrega ou exposicao por tenant"
        in ROUTER_SOURCE
    )


def test_metricas_exigem_admin_saas():
    assert (
        "def obter_metricas_avisos_saas("
        in ROUTER_SOURCE
    )

    bloco = ROUTER_SOURCE.split(
        "def obter_metricas_avisos_saas(",
        1,
    )[1].split(
        '@router.get("/api/saas/avisos")',
        1,
    )[0]

    assert (
        "obter_saas_admin_logado"
        in bloco
    )
