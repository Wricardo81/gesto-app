from pathlib import Path

from fastapi.routing import APIRoute

from database import SessaoLocal
from routers.saas_router import (
    obter_metricas_retencao_historica_saas,
    router,
)


ROOT = Path(__file__).resolve().parents[2]

ROUTER_TEXT = (
    ROOT
    / "backend"
    / "routers"
    / "saas_router.py"
).read_text(
    encoding="utf-8"
)


def test_rota_historica_existe():
    rotas = {
        rota.path
        for rota in router.routes
        if isinstance(
            rota,
            APIRoute,
        )
    }

    assert (
        "/api/saas/retencao/metricas-historicas"
        in rotas
    )


def test_rota_historica_exige_admin_saas():
    inicio = ROUTER_TEXT.find(
        '@router.get("/retencao/metricas-historicas")'
    )

    assert inicio >= 0

    bloco = ROUTER_TEXT[inicio:]

    assert (
        "obter_saas_admin_logado"
        in bloco
    )


def test_rota_nao_inventa_historico():
    inicio = ROUTER_TEXT.find(
        '@router.get("/retencao/metricas-historicas")'
    )

    assert inicio >= 0

    bloco = ROUTER_TEXT[inicio:]

    assert (
        '"historico_anterior_inferido": False'
        in bloco
    )

    assert (
        '"trial_incluido_no_churn": False'
        in bloco
    )


def test_api_real_retorna_contrato_historico():
    db = SessaoLocal()

    try:
        resposta = (
            obter_metricas_retencao_historica_saas(
                db=db,
                _usuario_admin="teste-19c4",
            )
        )

        for campo in [
            "estado",
            "referencia_em",
            "janela_minima_dias",
            "total_baselines",
            "baselines_maduras",
            "baselines_em_formacao",
            "clientes_coorte_madura",
            "retidos_fim_janela",
            "perdas_liquidas",
            "cancelamentos_observados",
            "reativacoes_observadas",
            "taxa_retencao_pct",
            "taxa_churn_pct",
            "criterio",
        ]:
            assert campo in resposta

        assert (
            resposta["janela_minima_dias"]
            == 30
        )

        assert (
            resposta["total_baselines"]
            > 0
        )

        if (
            resposta["baselines_maduras"]
            == 0
        ):
            assert (
                resposta["estado"]
                == "janela_em_formacao"
            )

            assert (
                resposta["taxa_retencao_pct"]
                is None
            )

            assert (
                resposta["taxa_churn_pct"]
                is None
            )

    finally:
        db.close()
