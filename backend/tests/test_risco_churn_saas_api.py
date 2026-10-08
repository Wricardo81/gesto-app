from pathlib import Path

from fastapi.routing import APIRoute

import models
from database import SessaoLocal
from routers.saas_router import (
    obter_risco_retencao_saas,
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


def test_rota_retencao_risco_existe():
    rotas = {
        rota.path
        for rota in router.routes
        if isinstance(
            rota,
            APIRoute,
        )
    }

    assert (
        "/api/saas/retencao/risco"
        in rotas
    )


def test_rota_exige_admin_saas():
    inicio = ROUTER_TEXT.find(
        '@router.get("/retencao/risco")'
    )

    assert inicio >= 0

    bloco = ROUTER_TEXT[inicio:]

    assert (
        "Depends("
        in bloco
    )

    assert (
        "obter_saas_admin_logado"
        in bloco
    )


def test_rota_usa_motor_real():
    inicio = ROUTER_TEXT.find(
        '@router.get("/retencao/risco")'
    )

    bloco = ROUTER_TEXT[inicio:]

    assert (
        "coletar_sinais_risco_churn("
        in bloco
    )

    assert (
        "avaliar_risco_churn("
        in bloco
    )


def test_rota_expoe_dimensoes_separadas():
    inicio = ROUTER_TEXT.find(
        '@router.get("/retencao/risco")'
    )

    bloco = ROUTER_TEXT[inicio:]

    for campo in [
        '"classificacao_geral"',
        '"risco_financeiro"',
        '"risco_uso"',
        '"onboarding"',
        '"motivos"',
        '"sinais"',
    ]:
        assert campo in bloco


def test_api_real_retorna_resumo_e_empresas():
    db = SessaoLocal()

    try:
        resposta = obter_risco_retencao_saas(
            db=db,
            _usuario_admin="teste-19b4",
        )

        assert "resumo" in resposta
        assert "empresas" in resposta
        assert "criterio" in resposta

        total_banco = (
            db.query(models.Barbearia)
            .count()
        )

        assert (
            resposta["resumo"]["total"]
            == total_banco
        )

        assert (
            len(resposta["empresas"])
            == total_banco
        )

        soma = sum(
            resposta["resumo"][chave]
            for chave in [
                "alto",
                "medio",
                "baixo",
                "onboarding",
                "dados_insuficientes",
                "interrompido",
            ]
        )

        assert soma == total_banco

        for empresa in resposta["empresas"]:
            assert "barbearia_id" in empresa
            assert "slug" in empresa
            assert "classificacao_geral" in empresa
            assert "risco_financeiro" in empresa
            assert "risco_uso" in empresa
            assert "onboarding" in empresa
            assert "motivos" in empresa
            assert "sinais" in empresa

            sinais = empresa["sinais"]

            assert (
                "total_agendamentos_criados"
                in sinais
            )

            assert "criados_7d" in sinais
            assert "criados_30d" in sinais

            assert (
                "criados_30d_anteriores"
                in sinais
            )

    finally:
        db.close()
