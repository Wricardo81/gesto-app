from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from sqlalchemy.orm import Session

import models


@dataclass(frozen=True)
class EstadoAssinatura:
    status_assinatura: str | None
    status_pagamento: str | None
    plano_codigo: str | None
    plano_periodicidade: str | None
    plano_ativo: bool | None
    valor_mensal: float | None


def capturar_estado_assinatura(
    barbearia: models.Barbearia,
) -> EstadoAssinatura:
    return EstadoAssinatura(
        status_assinatura=barbearia.status_assinatura,
        status_pagamento=barbearia.status_pagamento,
        plano_codigo=barbearia.plano_codigo,
        plano_periodicidade=barbearia.plano_periodicidade,
        plano_ativo=barbearia.plano_ativo,
        valor_mensal=barbearia.valor_mensal,
    )


def estado_assinatura_mudou(
    anterior: EstadoAssinatura,
    novo: EstadoAssinatura,
) -> bool:
    return anterior != novo


def registrar_evento_ciclo_vida_assinatura(
    db: Session,
    *,
    barbearia: models.Barbearia,
    tipo_evento: str,
    origem: str,
    estado_anterior: EstadoAssinatura,
    estado_novo: EstadoAssinatura | None = None,
    referencia_externa: str | None = None,
    detalhes: dict[str, Any] | None = None,
    registrar_sem_alteracao: bool = False,
) -> models.EventoCicloVidaAssinatura | None:
    tipo_normalizado = str(
        tipo_evento or ""
    ).strip().lower()

    origem_normalizada = str(
        origem or ""
    ).strip().lower()

    if not tipo_normalizado:
        raise ValueError(
            "tipo_evento e obrigatorio."
        )

    if not origem_normalizada:
        raise ValueError(
            "origem e obrigatoria."
        )

    if estado_novo is None:
        estado_novo = capturar_estado_assinatura(
            barbearia
        )

    if (
        not registrar_sem_alteracao
        and not estado_assinatura_mudou(
            estado_anterior,
            estado_novo,
        )
    ):
        return None

    detalhes_json = None

    if detalhes is not None:
        detalhes_json = json.dumps(
            detalhes,
            ensure_ascii=False,
            sort_keys=True,
            default=str,
        )

    evento = models.EventoCicloVidaAssinatura(
        barbearia_id=barbearia.id,
        tenant_slug=barbearia.slug,
        tipo_evento=tipo_normalizado,
        origem=origem_normalizada,
        status_assinatura_anterior=(
            estado_anterior.status_assinatura
        ),
        status_assinatura_novo=(
            estado_novo.status_assinatura
        ),
        status_pagamento_anterior=(
            estado_anterior.status_pagamento
        ),
        status_pagamento_novo=(
            estado_novo.status_pagamento
        ),
        plano_codigo_anterior=(
            estado_anterior.plano_codigo
        ),
        plano_codigo_novo=(
            estado_novo.plano_codigo
        ),
        plano_periodicidade_anterior=(
            estado_anterior.plano_periodicidade
        ),
        plano_periodicidade_novo=(
            estado_novo.plano_periodicidade
        ),
        plano_ativo_anterior=(
            estado_anterior.plano_ativo
        ),
        plano_ativo_novo=(
            estado_novo.plano_ativo
        ),
        valor_mensal_anterior=(
            estado_anterior.valor_mensal
        ),
        valor_mensal_novo=(
            estado_novo.valor_mensal
        ),
        referencia_externa=(
            str(referencia_externa).strip()
            if referencia_externa
            else None
        ),
        detalhes=detalhes_json,
    )

    db.add(evento)

    return evento
