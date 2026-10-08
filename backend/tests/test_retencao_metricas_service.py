from datetime import datetime, timedelta

from services.retencao_historico_service import (
    calcular_metricas_retencao_por_eventos,
)


class Evento:
    def __init__(
        self,
        *,
        barbearia_id,
        ocorrido_em,
        assinatura="active",
        pagamento="em_dia",
        anterior=True,
        novo=True,
    ):
        self.barbearia_id = barbearia_id
        self.ocorrido_em = ocorrido_em
        self.status_assinatura_novo = assinatura
        self.status_pagamento_novo = pagamento
        self.plano_ativo_anterior = anterior
        self.plano_ativo_novo = novo


REFERENCIA = datetime(
    2026,
    11,
    10,
    12,
    0,
    0,
)


def baseline(
    tenant_id,
    *,
    dias=31,
    assinatura="active",
    pagamento="em_dia",
    ativo=True,
):
    return Evento(
        barbearia_id=tenant_id,
        ocorrido_em=(
            REFERENCIA
            - timedelta(days=dias)
        ),
        assinatura=assinatura,
        pagamento=pagamento,
        anterior=ativo,
        novo=ativo,
    )


def test_sem_baseline_nao_publica_taxas():
    resultado = (
        calcular_metricas_retencao_por_eventos(
            [],
            {},
            referencia=REFERENCIA,
        )
    )

    assert resultado.estado == "sem_baseline"
    assert resultado.taxa_retencao_pct is None
    assert resultado.taxa_churn_pct is None


def test_baseline_recente_fica_em_formacao():
    base = baseline(
        1,
        dias=5,
    )

    resultado = (
        calcular_metricas_retencao_por_eventos(
            [base],
            {
                1: [base],
            },
            referencia=REFERENCIA,
        )
    )

    assert (
        resultado.estado
        == "janela_em_formacao"
    )

    assert resultado.baselines_maduras == 0
    assert resultado.baselines_em_formacao == 1
    assert resultado.taxa_retencao_pct is None
    assert resultado.taxa_churn_pct is None


def test_trial_maduro_nao_entra_na_coorte_de_churn():
    base = baseline(
        1,
        dias=31,
        assinatura="trial",
        pagamento="trial",
    )

    resultado = (
        calcular_metricas_retencao_por_eventos(
            [base],
            {
                1: [base],
            },
            referencia=REFERENCIA,
        )
    )

    assert (
        resultado.estado
        == "sem_coorte_elegivel"
    )

    assert resultado.baselines_maduras == 1
    assert resultado.clientes_coorte_madura == 0
    assert resultado.taxa_churn_pct is None


def test_cliente_retido_apos_30_dias_tem_retencao_100():
    base = baseline(
        1,
    )

    resultado = (
        calcular_metricas_retencao_por_eventos(
            [base],
            {
                1: [base],
            },
            referencia=REFERENCIA,
        )
    )

    assert resultado.estado == "observavel"
    assert resultado.clientes_coorte_madura == 1
    assert resultado.retidos_fim_janela == 1
    assert resultado.perdas_liquidas == 0
    assert resultado.taxa_retencao_pct == 100.0
    assert resultado.taxa_churn_pct == 0.0


def test_cancelamento_reduz_retencao():
    base = baseline(
        1,
    )

    cancelamento = Evento(
        barbearia_id=1,
        ocorrido_em=(
            REFERENCIA
            - timedelta(days=10)
        ),
        anterior=True,
        novo=False,
    )

    resultado = (
        calcular_metricas_retencao_por_eventos(
            [base],
            {
                1: [
                    base,
                    cancelamento,
                ],
            },
            referencia=REFERENCIA,
        )
    )

    assert resultado.cancelamentos_observados == 1
    assert resultado.retidos_fim_janela == 0
    assert resultado.perdas_liquidas == 1
    assert resultado.taxa_retencao_pct == 0.0
    assert resultado.taxa_churn_pct == 100.0


def test_reativacao_recupera_retencao_liquida():
    base = baseline(
        1,
    )

    cancelamento = Evento(
        barbearia_id=1,
        ocorrido_em=(
            REFERENCIA
            - timedelta(days=20)
        ),
        anterior=True,
        novo=False,
    )

    reativacao = Evento(
        barbearia_id=1,
        ocorrido_em=(
            REFERENCIA
            - timedelta(days=5)
        ),
        anterior=False,
        novo=True,
    )

    resultado = (
        calcular_metricas_retencao_por_eventos(
            [base],
            {
                1: [
                    base,
                    cancelamento,
                    reativacao,
                ],
            },
            referencia=REFERENCIA,
        )
    )

    assert resultado.cancelamentos_observados == 1
    assert resultado.reativacoes_observadas == 1
    assert resultado.retidos_fim_janela == 1
    assert resultado.perdas_liquidas == 0
    assert resultado.taxa_retencao_pct == 100.0
    assert resultado.taxa_churn_pct == 0.0


def test_duas_empresas_uma_perdida_resulta_em_50_porcento():
    base_1 = baseline(
        1,
    )

    base_2 = baseline(
        2,
    )

    cancelamento = Evento(
        barbearia_id=2,
        ocorrido_em=(
            REFERENCIA
            - timedelta(days=3)
        ),
        anterior=True,
        novo=False,
    )

    resultado = (
        calcular_metricas_retencao_por_eventos(
            [
                base_1,
                base_2,
            ],
            {
                1: [base_1],
                2: [
                    base_2,
                    cancelamento,
                ],
            },
            referencia=REFERENCIA,
        )
    )

    assert resultado.clientes_coorte_madura == 2
    assert resultado.retidos_fim_janela == 1
    assert resultado.perdas_liquidas == 1
    assert resultado.taxa_retencao_pct == 50.0
    assert resultado.taxa_churn_pct == 50.0


def test_evento_futuro_nao_afeta_metrica():
    base = baseline(
        1,
    )

    evento_futuro = Evento(
        barbearia_id=1,
        ocorrido_em=(
            REFERENCIA
            + timedelta(days=1)
        ),
        anterior=True,
        novo=False,
    )

    resultado = (
        calcular_metricas_retencao_por_eventos(
            [base],
            {
                1: [
                    base,
                    evento_futuro,
                ],
            },
            referencia=REFERENCIA,
        )
    )

    assert resultado.retidos_fim_janela == 1
    assert resultado.cancelamentos_observados == 0


def test_janela_invalida_e_rejeitada():
    base = baseline(
        1,
    )

    try:
        calcular_metricas_retencao_por_eventos(
            [base],
            {
                1: [base],
            },
            referencia=REFERENCIA,
            janela_minima_dias=0,
        )

    except ValueError:
        pass

    else:
        raise AssertionError(
            "Janela invalida deveria falhar."
        )
