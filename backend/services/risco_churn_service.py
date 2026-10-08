from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

import models
STATUS_TRIAL_ASSINATURA = {
    "trial",
}

STATUS_TRIAL_PAGAMENTO = {
    "trial",
    "teste",
}

STATUS_FINANCEIRO_SAUDAVEL = {
    "em_dia",
}

STATUS_FINANCEIRO_ATENCAO = {
    "pendente",
}

STATUS_FINANCEIRO_CRITICO = {
    "vencido",
    "cancelado",
}


@dataclass(frozen=True)
class SinaisRiscoChurn:
    plano_ativo: bool
    status_assinatura: str | None
    status_pagamento: str | None
    total_agendamentos_criados: int
    criados_7d: int
    criados_30d: int
    criados_30d_anteriores: int
    dias_sem_criacao: int | None


@dataclass(frozen=True)
class ResultadoRiscoChurn:
    segmento: str
    estado_ciclo: str
    risco_financeiro: str
    risco_uso: str
    onboarding: str
    classificacao_geral: str
    motivos: tuple[str, ...]


def _normalizar(valor: str | None) -> str:
    return str(
        valor or ""
    ).strip().lower()


def identificar_segmento(
    sinais: SinaisRiscoChurn,
) -> str:
    status_assinatura = _normalizar(
        sinais.status_assinatura
    )

    status_pagamento = _normalizar(
        sinais.status_pagamento
    )

    if (
        status_assinatura
        in STATUS_TRIAL_ASSINATURA
        or status_pagamento
        in STATUS_TRIAL_PAGAMENTO
    ):
        return "trial"

    return "cliente"


def classificar_financeiro(
    sinais: SinaisRiscoChurn,
    *,
    segmento: str,
) -> tuple[str, str | None]:
    if segmento == "trial":
        return (
            "nao_aplicavel",
            None,
        )

    status = _normalizar(
        sinais.status_pagamento
    )

    if status in STATUS_FINANCEIRO_CRITICO:
        return (
            "critico",
            f"status_pagamento={status}",
        )

    if status in STATUS_FINANCEIRO_ATENCAO:
        return (
            "atencao",
            f"status_pagamento={status}",
        )

    if status in STATUS_FINANCEIRO_SAUDAVEL:
        return (
            "saudavel",
            None,
        )

    return (
        "sem_dados",
        "status financeiro sem classificacao conhecida",
    )


def classificar_onboarding(
    sinais: SinaisRiscoChurn,
    *,
    segmento: str,
) -> tuple[str, str | None]:
    if segmento != "trial":
        return (
            "nao_aplicavel",
            None,
        )

    if sinais.total_agendamentos_criados > 0:
        return (
            "ativado",
            None,
        )

    return (
        "sem_ativacao",
        "trial ainda sem atividade registrada no produto",
    )


def classificar_uso(
    sinais: SinaisRiscoChurn,
    *,
    segmento: str,
) -> tuple[str, str | None]:
    if segmento == "trial":
        return (
            "nao_aplicavel",
            None,
        )

    if sinais.total_agendamentos_criados <= 0:
        return (
            "sem_base",
            "ainda nao existe historico de uso suficiente",
        )

    anterior = sinais.criados_30d_anteriores
    atual = sinais.criados_30d

    if anterior <= 0:
        if atual > 0:
            return (
                "ativo_sem_comparativo",
                None,
            )

        return (
            "sem_base_com_historico",
            "existe historico, mas ainda nao ha janela comparavel",
        )

    if atual == 0:
        return (
            "critico",
            "atividade caiu para zero em relacao aos 30 dias anteriores",
        )

    proporcao = atual / anterior

    if proporcao < 0.5:
        return (
            "atencao",
            "atividade atual ficou abaixo de 50% da janela anterior",
        )

    return (
        "saudavel",
        None,
    )


def avaliar_risco_churn(
    sinais: SinaisRiscoChurn,
) -> ResultadoRiscoChurn:
    motivos: list[str] = []

    segmento = identificar_segmento(
        sinais
    )

    estado_ciclo = (
        "vigente"
        if sinais.plano_ativo
        else "interrompido"
    )

    if estado_ciclo == "interrompido":
        motivos.append(
            "plano_ativo=False"
        )

    risco_financeiro, motivo_financeiro = (
        classificar_financeiro(
            sinais,
            segmento=segmento,
        )
    )

    if motivo_financeiro:
        motivos.append(
            motivo_financeiro
        )

    onboarding, motivo_onboarding = (
        classificar_onboarding(
            sinais,
            segmento=segmento,
        )
    )

    if motivo_onboarding:
        motivos.append(
            motivo_onboarding
        )

    risco_uso, motivo_uso = (
        classificar_uso(
            sinais,
            segmento=segmento,
        )
    )

    if motivo_uso:
        motivos.append(
            motivo_uso
        )

    if estado_ciclo == "interrompido":
        classificacao_geral = "interrompido"

    elif segmento == "trial":
        classificacao_geral = "onboarding"

    elif risco_financeiro == "critico":
        classificacao_geral = "alto"

    elif risco_financeiro == "atencao":
        classificacao_geral = "medio"

    elif risco_uso == "critico":
        classificacao_geral = "alto"

    elif risco_uso == "atencao":
        classificacao_geral = "medio"

    elif (
        risco_financeiro == "saudavel"
        and risco_uso in {
            "saudavel",
            "ativo_sem_comparativo",
        }
    ):
        classificacao_geral = "baixo"

    else:
        classificacao_geral = "dados_insuficientes"

    return ResultadoRiscoChurn(
        segmento=segmento,
        estado_ciclo=estado_ciclo,
        risco_financeiro=risco_financeiro,
        risco_uso=risco_uso,
        onboarding=onboarding,
        classificacao_geral=classificacao_geral,
        motivos=tuple(motivos),
    )


def coletar_sinais_risco_churn(
    db: Session,
    barbearia: models.Barbearia,
    *,
    referencia: datetime | None = None,
) -> SinaisRiscoChurn:
    agora = (
        referencia
        or datetime.now(
            UTC
        ).replace(
            tzinfo=None
        )
    )

    inicio_7d = (
        agora
        - timedelta(days=7)
    )

    inicio_30d = (
        agora
        - timedelta(days=30)
    )

    inicio_60d = (
        agora
        - timedelta(days=60)
    )

    slug = barbearia.slug

    total_agendamentos = (
        db.query(
            func.count(
                models.Agendamento.id
            )
        )
        .filter(
            models.Agendamento.barbearia_slug
            == slug
        )
        .scalar()
        or 0
    )

    criados_7d = (
        db.query(
            func.count(
                models.Agendamento.id
            )
        )
        .filter(
            models.Agendamento.barbearia_slug
            == slug,
            models.Agendamento.criado_em
            >= inicio_7d,
            models.Agendamento.criado_em
            <= agora,
        )
        .scalar()
        or 0
    )

    criados_30d = (
        db.query(
            func.count(
                models.Agendamento.id
            )
        )
        .filter(
            models.Agendamento.barbearia_slug
            == slug,
            models.Agendamento.criado_em
            >= inicio_30d,
            models.Agendamento.criado_em
            <= agora,
        )
        .scalar()
        or 0
    )

    criados_30d_anteriores = (
        db.query(
            func.count(
                models.Agendamento.id
            )
        )
        .filter(
            models.Agendamento.barbearia_slug
            == slug,
            models.Agendamento.criado_em
            >= inicio_60d,
            models.Agendamento.criado_em
            < inicio_30d,
        )
        .scalar()
        or 0
    )

    ultimo_criado_em = (
        db.query(
            func.max(
                models.Agendamento.criado_em
            )
        )
        .filter(
            models.Agendamento.barbearia_slug
            == slug
        )
        .scalar()
    )

    dias_sem_criacao = None

    if ultimo_criado_em is not None:
        dias_sem_criacao = max(
            0,
            (
                agora
                - ultimo_criado_em
            ).days,
        )

    return SinaisRiscoChurn(
        plano_ativo=bool(
            barbearia.plano_ativo
        ),
        status_assinatura=(
            barbearia.status_assinatura
        ),
        status_pagamento=(
            barbearia.status_pagamento
        ),
        total_agendamentos_criados=int(
            total_agendamentos
        ),
        criados_7d=int(
            criados_7d
        ),
        criados_30d=int(
            criados_30d
        ),
        criados_30d_anteriores=int(
            criados_30d_anteriores
        ),
        dias_sem_criacao=(
            int(
                dias_sem_criacao
            )
            if dias_sem_criacao
            is not None
            else None
        ),
    )


def avaliar_risco_churn_tenant(
    db: Session,
    barbearia: models.Barbearia,
    *,
    referencia: datetime | None = None,
) -> ResultadoRiscoChurn:
    sinais = coletar_sinais_risco_churn(
        db,
        barbearia,
        referencia=referencia,
    )

    return avaliar_risco_churn(
        sinais
    )
