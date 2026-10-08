from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

import models

from services.ciclo_vida_assinatura_service import (
    capturar_estado_assinatura,
    registrar_evento_ciclo_vida_assinatura,
)


TIPO_EVENTO_BASELINE_RETENCAO = (
    "baseline_observacao_retencao"
)

ORIGEM_BASELINE_RETENCAO = (
    "retencao_baseline"
)


@dataclass(frozen=True)
class EstadoHistoricoRetencao:
    possui_baseline: bool
    baseline_em: datetime | None
    total_eventos_observados: int
    historico_pronto: bool


def obter_evento_baseline_retencao(
    db: Session,
    barbearia_id: int,
):
    return (
        db.query(
            models.EventoCicloVidaAssinatura
        )
        .filter(
            models.EventoCicloVidaAssinatura.barbearia_id
            == barbearia_id,
            models.EventoCicloVidaAssinatura.tipo_evento
            == TIPO_EVENTO_BASELINE_RETENCAO,
        )
        .order_by(
            models.EventoCicloVidaAssinatura.ocorrido_em.asc()
        )
        .first()
    )


def obter_estado_historico_retencao(
    db: Session,
    barbearia_id: int,
) -> EstadoHistoricoRetencao:
    baseline = obter_evento_baseline_retencao(
        db,
        barbearia_id,
    )

    total_eventos = (
        db.query(
            models.EventoCicloVidaAssinatura
        )
        .filter(
            models.EventoCicloVidaAssinatura.barbearia_id
            == barbearia_id
        )
        .count()
    )

    possui_baseline = baseline is not None

    return EstadoHistoricoRetencao(
        possui_baseline=possui_baseline,
        baseline_em=(
            baseline.ocorrido_em
            if baseline
            else None
        ),
        total_eventos_observados=int(
            total_eventos or 0
        ),
        historico_pronto=possui_baseline,
    )


def criar_baseline_observacao_retencao(
    db: Session,
    barbearia: models.Barbearia,
):
    existente = obter_evento_baseline_retencao(
        db,
        barbearia.id,
    )

    if existente is not None:
        return existente

    estado_atual = capturar_estado_assinatura(
        barbearia
    )

    return registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento=TIPO_EVENTO_BASELINE_RETENCAO,
        origem=ORIGEM_BASELINE_RETENCAO,
        estado_anterior=estado_atual,
        estado_novo=estado_atual,
        registrar_sem_alteracao=True,
        detalhes={
            "finalidade": (
                "inicio_da_janela_observavel_de_retencao"
            ),
            "historico_anterior_inferido": False,
        },
    )


@dataclass(frozen=True)
class MetricasRetencaoHistorica:
    referencia_em: datetime
    janela_minima_dias: int
    total_baselines: int
    baselines_maduras: int
    baselines_em_formacao: int
    clientes_coorte_madura: int
    retidos_fim_janela: int
    perdas_liquidas: int
    cancelamentos_observados: int
    reativacoes_observadas: int
    taxa_retencao_pct: float | None
    taxa_churn_pct: float | None
    estado: str


def _normalizar_status_retencao(
    valor: str | None,
) -> str:
    return str(
        valor or ""
    ).strip().lower()


def _baseline_e_trial(
    baseline,
) -> bool:
    status_assinatura = (
        _normalizar_status_retencao(
            baseline.status_assinatura_novo
        )
    )

    status_pagamento = (
        _normalizar_status_retencao(
            baseline.status_pagamento_novo
        )
    )

    return (
        status_assinatura == "trial"
        or status_pagamento
        in {
            "trial",
            "teste",
        }
    )


def _baseline_e_cliente_elegivel(
    baseline,
) -> bool:
    return (
        baseline.plano_ativo_novo is True
        and not _baseline_e_trial(
            baseline
        )
    )


def calcular_metricas_retencao_por_eventos(
    baselines,
    eventos_por_tenant,
    *,
    referencia: datetime,
    janela_minima_dias: int = 30,
) -> MetricasRetencaoHistorica:
    if janela_minima_dias <= 0:
        raise ValueError(
            "janela_minima_dias deve ser maior que zero."
        )

    limite_maturidade = (
        referencia
        - timedelta(
            days=janela_minima_dias
        )
    )

    baselines_validas = [
        baseline
        for baseline in baselines
        if (
            baseline.ocorrido_em
            is not None
            and baseline.ocorrido_em
            <= referencia
        )
    ]

    baselines_maduras = [
        baseline
        for baseline in baselines_validas
        if baseline.ocorrido_em
        <= limite_maturidade
    ]

    baselines_em_formacao = (
        len(baselines_validas)
        - len(baselines_maduras)
    )

    coorte = [
        baseline
        for baseline in baselines_maduras
        if _baseline_e_cliente_elegivel(
            baseline
        )
    ]

    retidos = 0
    cancelamentos = 0
    reativacoes = 0

    for baseline in coorte:
        ativo_atual = bool(
            baseline.plano_ativo_novo
        )

        eventos = eventos_por_tenant.get(
            baseline.barbearia_id,
            [],
        )

        for evento in eventos:
            ocorrido_em = evento.ocorrido_em

            if ocorrido_em is None:
                continue

            if ocorrido_em <= baseline.ocorrido_em:
                continue

            if ocorrido_em > referencia:
                continue

            anterior = (
                evento.plano_ativo_anterior
            )

            novo = (
                evento.plano_ativo_novo
            )

            if (
                anterior is True
                and novo is False
            ):
                cancelamentos += 1

            if (
                anterior is False
                and novo is True
            ):
                reativacoes += 1

            if novo is not None:
                ativo_atual = bool(
                    novo
                )

        if ativo_atual:
            retidos += 1

    clientes_coorte = len(
        coorte
    )

    perdas_liquidas = (
        clientes_coorte
        - retidos
    )

    taxa_retencao = None
    taxa_churn = None

    if clientes_coorte > 0:
        taxa_retencao = round(
            (
                retidos
                / clientes_coorte
            )
            * 100,
            2,
        )

        taxa_churn = round(
            (
                perdas_liquidas
                / clientes_coorte
            )
            * 100,
            2,
        )

    if not baselines_validas:
        estado = "sem_baseline"

    elif not baselines_maduras:
        estado = "janela_em_formacao"

    elif clientes_coorte == 0:
        estado = "sem_coorte_elegivel"

    else:
        estado = "observavel"

    return MetricasRetencaoHistorica(
        referencia_em=referencia,
        janela_minima_dias=(
            janela_minima_dias
        ),
        total_baselines=len(
            baselines_validas
        ),
        baselines_maduras=len(
            baselines_maduras
        ),
        baselines_em_formacao=(
            baselines_em_formacao
        ),
        clientes_coorte_madura=(
            clientes_coorte
        ),
        retidos_fim_janela=retidos,
        perdas_liquidas=(
            perdas_liquidas
        ),
        cancelamentos_observados=(
            cancelamentos
        ),
        reativacoes_observadas=(
            reativacoes
        ),
        taxa_retencao_pct=(
            taxa_retencao
        ),
        taxa_churn_pct=(
            taxa_churn
        ),
        estado=estado,
    )


def calcular_metricas_retencao_historica(
    db: Session,
    *,
    referencia: datetime,
    janela_minima_dias: int = 30,
) -> MetricasRetencaoHistorica:
    baselines = (
        db.query(
            models.EventoCicloVidaAssinatura
        )
        .filter(
            models.EventoCicloVidaAssinatura.tipo_evento
            == TIPO_EVENTO_BASELINE_RETENCAO,
            models.EventoCicloVidaAssinatura.ocorrido_em
            <= referencia,
        )
        .order_by(
            models.EventoCicloVidaAssinatura.ocorrido_em.asc()
        )
        .all()
    )

    ids = {
        baseline.barbearia_id
        for baseline in baselines
    }

    eventos_por_tenant = {
        barbearia_id: []
        for barbearia_id in ids
    }

    if ids:
        eventos = (
            db.query(
                models.EventoCicloVidaAssinatura
            )
            .filter(
                models.EventoCicloVidaAssinatura.barbearia_id.in_(
                    ids
                ),
                models.EventoCicloVidaAssinatura.ocorrido_em
                <= referencia,
            )
            .order_by(
                models.EventoCicloVidaAssinatura.ocorrido_em.asc()
            )
            .all()
        )

        for evento in eventos:
            eventos_por_tenant.setdefault(
                evento.barbearia_id,
                [],
            ).append(
                evento
            )

    return calcular_metricas_retencao_por_eventos(
        baselines,
        eventos_por_tenant,
        referencia=referencia,
        janela_minima_dias=(
            janela_minima_dias
        ),
    )
