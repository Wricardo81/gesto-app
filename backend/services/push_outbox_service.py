from __future__ import annotations

import json

from datetime import UTC, datetime, timedelta
from typing import Callable

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models


STATUS_PENDENTE = "pendente"
STATUS_PROCESSANDO = "processando"
STATUS_ENVIADA = "enviada"
STATUS_ERRO = "erro"
STATUS_ESGOTADA = "esgotada"

MAX_TENTATIVAS_OUTBOX = 5

CLAIM_EXPIRA_SEGUNDOS = 300

BACKOFF_SEGUNDOS = (
    30,
    120,
    300,
    900,
    3600,
)


def agora_utc_naive() -> datetime:
    return datetime.now(
        UTC
    ).replace(
        tzinfo=None
    )


def normalizar_chave_idempotencia(
    valor: str,
) -> str:
    chave = str(
        valor or ""
    ).strip()

    if not chave:
        raise HTTPException(
            status_code=422,
            detail=(
                "Chave de idempotencia "
                "da outbox Push nao informada."
            ),
        )

    return chave


def buscar_evento_outbox(
    db: Session,
    *,
    barbearia_slug: str,
    chave_idempotencia: str,
):
    tenant = str(
        barbearia_slug or ""
    ).strip()

    chave = normalizar_chave_idempotencia(
        chave_idempotencia
    )

    if not tenant:
        raise HTTPException(
            status_code=422,
            detail="Tenant da outbox Push nao informado.",
        )

    return (
        db.query(
            models.OutboxPush
        )
        .filter(
            models.OutboxPush.barbearia_slug
            == tenant,

            models.OutboxPush.chave_idempotencia
            == chave,
        )
        .first()
    )


def criar_ou_obter_evento_outbox(
    db: Session,
    *,
    barbearia_slug: str,
    chave_idempotencia: str,
    evento: str,
    payload: str,
    agendamento_id: int | None = None,
    commit: bool = True,
):
    tenant = str(
        barbearia_slug or ""
    ).strip()

    chave = normalizar_chave_idempotencia(
        chave_idempotencia
    )

    tipo_evento = str(
        evento or ""
    ).strip()

    conteudo = str(
        payload or ""
    ).strip()

    if not tenant:
        raise HTTPException(
            status_code=422,
            detail="Tenant da outbox Push nao informado.",
        )

    if not tipo_evento:
        raise HTTPException(
            status_code=422,
            detail="Evento da outbox Push nao informado.",
        )

    if not conteudo:
        raise HTTPException(
            status_code=422,
            detail="Payload da outbox Push nao informado.",
        )

    existente = buscar_evento_outbox(
        db,
        barbearia_slug=tenant,
        chave_idempotencia=chave,
    )

    if existente:
        return existente

    agora = agora_utc_naive()

    registro = models.OutboxPush(
        barbearia_slug=tenant,
        chave_idempotencia=chave,
        evento=tipo_evento,
        agendamento_id=agendamento_id,
        payload=conteudo,
        status=STATUS_PENDENTE,
        tentativas=0,
        criado_em=agora,
        atualizado_em=agora,
    )

    db.add(
        registro
    )

    if not commit:
        db.flush()
        return registro

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        concorrente = buscar_evento_outbox(
            db,
            barbearia_slug=tenant,
            chave_idempotencia=chave,
        )

        if concorrente:
            return concorrente

        raise

    db.refresh(
        registro
    )

    return registro


def calcular_backoff_segundos(
    tentativas: int,
) -> int:
    indice = max(
        0,
        min(
            int(
                tentativas
            ) - 1,
            len(
                BACKOFF_SEGUNDOS
            ) - 1,
        ),
    )

    return BACKOFF_SEGUNDOS[
        indice
    ]


def claim_expirado_em(
    *,
    agora: datetime,
) -> datetime:
    return agora - timedelta(
        seconds=CLAIM_EXPIRA_SEGUNDOS
    )


def listar_eventos_recuperaveis(
    db: Session,
    *,
    limite: int = 50,
):
    if (
        not isinstance(
            limite,
            int,
        )
        or limite <= 0
        or limite > 500
    ):
        raise HTTPException(
            status_code=422,
            detail="Limite da outbox Push invalido.",
        )

    agora = agora_utc_naive()

    expirado_antes = claim_expirado_em(
        agora=agora
    )

    return (
        db.query(
            models.OutboxPush
        )
        .filter(
            models.OutboxPush.tentativas
            < MAX_TENTATIVAS_OUTBOX,

            (
                (
                    models.OutboxPush.status.in_(
                        [
                            STATUS_PENDENTE,
                            STATUS_ERRO,
                        ]
                    )
                )
                &
                (
                    (
                        models.OutboxPush
                        .proxima_tentativa_em
                        .is_(None)
                    )
                    |
                    (
                        models.OutboxPush
                        .proxima_tentativa_em
                        <= agora
                    )
                )
            )
            |
            (
                (
                    models.OutboxPush.status
                    == STATUS_PROCESSANDO
                )
                &
                (
                    models.OutboxPush
                    .processando_desde
                    <= expirado_antes
                )
            )
        )
        .order_by(
            models.OutboxPush.criado_em.asc(),
            models.OutboxPush.id.asc(),
        )
        .limit(
            limite
        )
        .all()
    )


def claim_eventos_outbox(
    db: Session,
    *,
    limite: int = 50,
):
    if (
        not isinstance(
            limite,
            int,
        )
        or limite <= 0
        or limite > 500
    ):
        raise HTTPException(
            status_code=422,
            detail="Limite da outbox Push invalido.",
        )

    agora = agora_utc_naive()

    expirado_antes = claim_expirado_em(
        agora=agora
    )

    query = (
        db.query(
            models.OutboxPush
        )
        .filter(
            models.OutboxPush.tentativas
            < MAX_TENTATIVAS_OUTBOX,

            (
                (
                    models.OutboxPush.status.in_(
                        [
                            STATUS_PENDENTE,
                            STATUS_ERRO,
                        ]
                    )
                )
                &
                (
                    (
                        models.OutboxPush
                        .proxima_tentativa_em
                        .is_(None)
                    )
                    |
                    (
                        models.OutboxPush
                        .proxima_tentativa_em
                        <= agora
                    )
                )
            )
            |
            (
                (
                    models.OutboxPush.status
                    == STATUS_PROCESSANDO
                )
                &
                (
                    models.OutboxPush
                    .processando_desde
                    <= expirado_antes
                )
            )
        )
        .order_by(
            models.OutboxPush.criado_em.asc(),
            models.OutboxPush.id.asc(),
        )
        .limit(
            limite
        )
    )

    dialecto = (
        db.get_bind()
        .dialect
        .name
    )

    if dialecto == "postgresql":
        query = query.with_for_update(
            skip_locked=True
        )

    eventos = query.all()

    for evento in eventos:
        evento.status = STATUS_PROCESSANDO

        evento.processando_desde = agora

        evento.proxima_tentativa_em = None

        evento.atualizado_em = agora

    db.commit()

    return eventos


def marcar_evento_enviado(
    db: Session,
    *,
    evento: models.OutboxPush,
):
    agora = agora_utc_naive()

    evento.status = STATUS_ENVIADA

    evento.ultimo_erro = None

    evento.enviado_em = agora

    evento.processando_desde = None

    evento.proxima_tentativa_em = None

    evento.atualizado_em = agora

    db.commit()

    db.refresh(
        evento
    )

    return evento


def marcar_evento_erro(
    db: Session,
    *,
    evento: models.OutboxPush,
    erro: str,
):
    agora = agora_utc_naive()

    tentativas = int(
        evento.tentativas or 0
    )

    evento.ultimo_erro = str(
        erro or "erro desconhecido"
    )

    evento.processando_desde = None

    if tentativas >= MAX_TENTATIVAS_OUTBOX:
        evento.status = STATUS_ESGOTADA

        evento.proxima_tentativa_em = None

    else:
        evento.status = STATUS_ERRO

        segundos = calcular_backoff_segundos(
            tentativas
        )

        evento.proxima_tentativa_em = (
            agora
            + timedelta(
                seconds=segundos
            )
        )

    evento.atualizado_em = agora

    db.commit()

    db.refresh(
        evento
    )

    return evento


def decodificar_payload(
    evento: models.OutboxPush,
) -> dict:
    try:
        payload = json.loads(
            evento.payload
        )

    except (
        TypeError,
        ValueError,
    ) as erro:
        raise ValueError(
            "Payload Push invalido."
        ) from erro

    if not isinstance(
        payload,
        dict,
    ):
        raise ValueError(
            "Payload Push deve ser um objeto JSON."
        )

    return payload


def tentar_entregar_evento_outbox(
    db: Session,
    *,
    evento: models.OutboxPush,
    entregador: Callable[
        [models.OutboxPush, dict],
        object,
    ],
):
    if evento.status == STATUS_ENVIADA:
        return {
            "enviado": True,
            "idempotente": True,
        }

    if evento.status == STATUS_ESGOTADA:
        raise HTTPException(
            status_code=409,
            detail=(
                "Evento da outbox Push "
                "esgotou tentativas."
            ),
        )

    evento.tentativas = int(
        evento.tentativas or 0
    ) + 1

    evento.atualizado_em = agora_utc_naive()

    db.commit()

    try:
        payload = decodificar_payload(
            evento
        )

        entregador(
            evento,
            payload,
        )

    except Exception as erro:
        marcar_evento_erro(
            db,
            evento=evento,
            erro=(
                str(
                    erro
                )
                or type(
                    erro
                ).__name__
            ),
        )

        raise

    marcar_evento_enviado(
        db,
        evento=evento,
    )

    return {
        "enviado": True,
        "idempotente": False,
    }


def processar_lote_outbox(
    db: Session,
    *,
    entregador: Callable[
        [models.OutboxPush, dict],
        object,
    ],
    limite: int = 50,
) -> dict:
    eventos = claim_eventos_outbox(
        db,
        limite=limite,
    )

    enviados = []
    falhas = []

    for evento in eventos:
        try:
            resultado = (
                tentar_entregar_evento_outbox(
                    db,
                    evento=evento,
                    entregador=entregador,
                )
            )

            enviados.append(
                {
                    "outbox_id":
                        evento.id,

                    "evento":
                        evento.evento,

                    **resultado,
                }
            )

        except Exception as erro:
            falhas.append(
                {
                    "outbox_id":
                        evento.id,

                    "evento":
                        evento.evento,

                    "erro":
                        str(
                            erro
                        )
                        or type(
                            erro
                        ).__name__,
                }
            )

    return {
        "selecionadas":
            len(
                eventos
            ),

        "enviadas":
            len(
                enviados
            ),

        "falhas":
            len(
                falhas
            ),

        "envios":
            enviados,

        "erros":
            falhas,
    }
