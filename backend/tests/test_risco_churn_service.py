from services.risco_churn_service import (
    ResultadoRiscoChurn,
    SinaisRiscoChurn,
    avaliar_risco_churn,
)


def sinais(**overrides):
    base = {
        "plano_ativo": True,
        "status_assinatura": "active",
        "status_pagamento": "em_dia",
        "total_agendamentos_criados": 10,
        "criados_7d": 2,
        "criados_30d": 6,
        "criados_30d_anteriores": 5,
        "dias_sem_criacao": 1,
    }

    base.update(
        overrides
    )

    return SinaisRiscoChurn(
        **base
    )


def test_trial_sem_uso_e_onboarding_nao_churn():
    resultado = avaliar_risco_churn(
        sinais(
            status_assinatura="trial",
            status_pagamento="trial",
            total_agendamentos_criados=0,
            criados_7d=0,
            criados_30d=0,
            criados_30d_anteriores=0,
            dias_sem_criacao=None,
        )
    )

    assert resultado.segmento == "trial"
    assert resultado.onboarding == "sem_ativacao"
    assert resultado.risco_uso == "nao_aplicavel"
    assert resultado.risco_financeiro == "nao_aplicavel"
    assert resultado.classificacao_geral == "onboarding"


def test_trial_com_uso_esta_ativado():
    resultado = avaliar_risco_churn(
        sinais(
            status_assinatura="trial",
            status_pagamento="em_dia",
            total_agendamentos_criados=5,
            criados_7d=5,
            criados_30d=5,
            criados_30d_anteriores=0,
            dias_sem_criacao=0,
        )
    )

    assert resultado.segmento == "trial"
    assert resultado.onboarding == "ativado"
    assert resultado.classificacao_geral == "onboarding"


def test_cliente_em_dia_sem_historico_tem_dados_insuficientes():
    resultado = avaliar_risco_churn(
        sinais(
            status_assinatura="checkout_criado",
            status_pagamento="em_dia",
            total_agendamentos_criados=0,
            criados_7d=0,
            criados_30d=0,
            criados_30d_anteriores=0,
            dias_sem_criacao=None,
        )
    )

    assert resultado.segmento == "cliente"
    assert resultado.risco_financeiro == "saudavel"
    assert resultado.risco_uso == "sem_base"
    assert (
        resultado.classificacao_geral
        == "dados_insuficientes"
    )


def test_pagamento_pendente_gera_risco_medio():
    resultado = avaliar_risco_churn(
        sinais(
            status_pagamento="pendente",
        )
    )

    assert resultado.risco_financeiro == "atencao"
    assert resultado.classificacao_geral == "medio"


def test_pagamento_cancelado_gera_risco_alto():
    resultado = avaliar_risco_churn(
        sinais(
            status_pagamento="cancelado",
        )
    )

    assert resultado.risco_financeiro == "critico"
    assert resultado.classificacao_geral == "alto"


def test_atividade_caiu_para_zero_gera_risco_alto():
    resultado = avaliar_risco_churn(
        sinais(
            criados_30d=0,
            criados_30d_anteriores=8,
            dias_sem_criacao=31,
        )
    )

    assert resultado.risco_uso == "critico"
    assert resultado.classificacao_geral == "alto"


def test_queda_abaixo_de_metade_gera_atencao():
    resultado = avaliar_risco_churn(
        sinais(
            criados_30d=4,
            criados_30d_anteriores=10,
        )
    )

    assert resultado.risco_uso == "atencao"
    assert resultado.classificacao_geral == "medio"


def test_uso_estavel_com_financeiro_saudavel_e_baixo_risco():
    resultado = avaliar_risco_churn(
        sinais(
            criados_30d=8,
            criados_30d_anteriores=10,
        )
    )

    assert resultado.risco_uso == "saudavel"
    assert resultado.risco_financeiro == "saudavel"
    assert resultado.classificacao_geral == "baixo"


def test_sem_janela_anterior_nao_inventa_queda():
    resultado = avaliar_risco_churn(
        sinais(
            total_agendamentos_criados=5,
            criados_30d=5,
            criados_30d_anteriores=0,
        )
    )

    assert (
        resultado.risco_uso
        == "ativo_sem_comparativo"
    )

    assert resultado.classificacao_geral == "baixo"


def test_plano_inativo_e_interrompido_sem_chamar_de_churn():
    resultado = avaliar_risco_churn(
        sinais(
            plano_ativo=False,
        )
    )

    assert resultado.estado_ciclo == "interrompido"
    assert resultado.classificacao_geral == "interrompido"
    assert "plano_ativo=False" in resultado.motivos


def test_resultado_e_tipado():
    resultado = avaliar_risco_churn(
        sinais()
    )

    assert isinstance(
        resultado,
        ResultadoRiscoChurn,
    )
