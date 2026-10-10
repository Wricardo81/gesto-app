import json
import logging
from urllib.parse import quote

from pywebpush import WebPushException, webpush
from sqlalchemy.orm import Session

import models
from settings import settings


logger = logging.getLogger("bitsagenda.push")


def _formatar_data_agendamento(valor) -> str:
    if hasattr(valor, "strftime"):
        return valor.strftime("%d/%m/%Y")

    return str(valor or "")


def _desativar_subscription(
    db: Session,
    subscription: models.PushSubscription,
) -> None:
    subscription.ativo = False
    db.add(subscription)


def notificar_novo_agendamento_admin(
    db: Session,
    agendamento: models.Agendamento,
) -> dict:
    resultado = {
        "enviadas": 0,
        "falhas": 0,
        "desativadas": 0,
    }

    try:
        if (
            not settings.vapid_private_key
            or not settings.vapid_subject
        ):
            logger.info(
                "push_skip_vapid_not_configured",
                extra={
                    "tenant_slug":
                        getattr(
                            agendamento,
                            "barbearia_slug",
                            None,
                        ),
                },
            )

            return resultado

        tenant_slug = str(
            getattr(
                agendamento,
                "barbearia_slug",
                "",
            )
            or ""
        ).strip()

        if not tenant_slug:
            return resultado

        empresa = (
            db.query(models.Barbearia)
            .filter(
                models.Barbearia.slug
                == tenant_slug
            )
            .first()
        )

        if not empresa:
            return resultado

        subscriptions = (
            db.query(models.PushSubscription)
            .filter(
                models.PushSubscription.barbearia_id
                == empresa.id,
                models.PushSubscription.contexto
                == "admin",
                models.PushSubscription.ativo.is_(True),
            )
            .all()
        )

        if not subscriptions:
            return resultado

        cliente = str(
            getattr(
                agendamento,
                "cliente_nome",
                "",
            )
            or "Cliente"
        ).strip()

        servico = str(
            getattr(
                agendamento,
                "servico",
                "",
            )
            or "Servico"
        ).strip()

        horario = str(
            getattr(
                agendamento,
                "horario",
                "",
            )
            or ""
        ).strip()

        data_formatada = (
            _formatar_data_agendamento(
                getattr(
                    agendamento,
                    "data",
                    None,
                )
            )
        )

        corpo = (
            f"{cliente} agendou {servico}"
        )

        if data_formatada and horario:
            corpo += (
                f" para {data_formatada}"
                f" as {horario}."
            )
        else:
            corpo += "."

        payload = json.dumps(
            {
                "title":
                    "Novo agendamento",
                "body":
                    corpo,
                "url": (
                    "./admin.html"
                    "?tenant="
                    f"{quote(tenant_slug)}"
                    "&secao=secao-agenda"
                ),
                "tag": (
                    "bitsagenda-novo-agendamento-"
                    f"{getattr(agendamento, 'id', 'novo')}"
                ),
                "renotify": True,
                "data": {
                    "tipo":
                        "novo_agendamento",
                    "agendamento_id":
                        getattr(
                            agendamento,
                            "id",
                            None,
                        ),
                    "tenant_slug":
                        tenant_slug,
                },
            },
            ensure_ascii=False,
        )

        houve_desativacao = False

        for subscription in subscriptions:
            try:
                webpush(
                    subscription_info={
                        "endpoint":
                            subscription.endpoint,
                        "keys": {
                            "p256dh":
                                subscription.p256dh,
                            "auth":
                                subscription.auth,
                        },
                    },
                    data=payload,
                    vapid_private_key=(
                        settings.vapid_private_key
                    ),
                    vapid_claims={
                        "sub":
                            settings.vapid_subject,
                    },
                    ttl=120,
                    timeout=10,
                )

                resultado["enviadas"] += 1

            except WebPushException as erro:
                resultado["falhas"] += 1

                status_code = (
                    erro.response.status_code
                    if erro.response is not None
                    else None
                )

                if status_code in {404, 410}:
                    _desativar_subscription(
                        db,
                        subscription,
                    )

                    resultado["desativadas"] += 1
                    houve_desativacao = True

                logger.warning(
                    "push_delivery_failed",
                    extra={
                        "tenant_slug":
                            tenant_slug,
                        "subscription_id":
                            subscription.id,
                        "status_code":
                            status_code,
                    },
                )

            except Exception:
                resultado["falhas"] += 1

                logger.exception(
                    "push_delivery_unexpected_error",
                    extra={
                        "tenant_slug":
                            tenant_slug,
                        "subscription_id":
                            subscription.id,
                    },
                )

        if houve_desativacao:
            db.commit()

        return resultado

    except Exception:
        logger.exception(
            "push_notification_failed_without_affecting_booking",
            extra={
                "tenant_slug":
                    getattr(
                        agendamento,
                        "barbearia_slug",
                        None,
                    ),
            },
        )

        return resultado

def _enviar_payload_push_admin_por_tenant(
    db: Session,
    tenant_slug: str,
    payload: str,
) -> dict:
    resultado = {
        "enviadas": 0,
        "falhas": 0,
        "desativadas": 0,
    }

    try:
        if (
            not settings.vapid_private_key
            or not settings.vapid_subject
        ):
            return resultado

        tenant = str(
            tenant_slug or ""
        ).strip()

        if not tenant:
            return resultado

        empresa = (
            db.query(models.Barbearia)
            .filter(
                models.Barbearia.slug
                == tenant
            )
            .first()
        )

        if not empresa:
            return resultado

        subscriptions = (
            db.query(models.PushSubscription)
            .filter(
                models.PushSubscription.barbearia_id
                == empresa.id,
                models.PushSubscription.contexto
                == "admin",
                models.PushSubscription.ativo.is_(True),
            )
            .all()
        )

        houve_desativacao = False

        for subscription in subscriptions:
            try:
                webpush(
                    subscription_info={
                        "endpoint":
                            subscription.endpoint,
                        "keys": {
                            "p256dh":
                                subscription.p256dh,
                            "auth":
                                subscription.auth,
                        },
                    },
                    data=payload,
                    vapid_private_key=(
                        settings.vapid_private_key
                    ),
                    vapid_claims={
                        "sub":
                            settings.vapid_subject,
                    },
                    ttl=120,
                    timeout=10,
                )

                resultado["enviadas"] += 1

            except WebPushException as erro:
                resultado["falhas"] += 1

                status_code = (
                    erro.response.status_code
                    if erro.response is not None
                    else None
                )

                if status_code in {404, 410}:
                    _desativar_subscription(
                        db,
                        subscription,
                    )

                    resultado["desativadas"] += 1
                    houve_desativacao = True

                logger.warning(
                    "push_delivery_failed",
                    extra={
                        "tenant_slug":
                            tenant,
                        "subscription_id":
                            subscription.id,
                        "status_code":
                            status_code,
                    },
                )

            except Exception:
                resultado["falhas"] += 1

                logger.exception(
                    "push_delivery_unexpected_error",
                    extra={
                        "tenant_slug":
                            tenant,
                        "subscription_id":
                            subscription.id,
                    },
                )

        if houve_desativacao:
            db.commit()

        return resultado

    except Exception:
        logger.exception(
            "push_delivery_failed_without_affecting_business_flow",
            extra={
                "tenant_slug":
                    str(
                        tenant_slug or ""
                    ).strip()
                    or None,
            },
        )

        return resultado


def _enviar_payload_push_admin(
    db: Session,
    agendamento: models.Agendamento,
    payload: str,
) -> dict:
    tenant_slug = str(
        getattr(
            agendamento,
            "barbearia_slug",
            "",
        )
        or ""
    ).strip()

    return _enviar_payload_push_admin_por_tenant(
        db=db,
        tenant_slug=tenant_slug,
        payload=payload,
    )


def entregar_evento_outbox_push(
    db: Session,
    evento: models.OutboxPush,
    payload: dict,
) -> dict:
    tenant_slug = str(
        getattr(
            evento,
            "barbearia_slug",
            "",
        )
        or ""
    ).strip()

    payload_serializado = json.dumps(
        payload,
        ensure_ascii=False,
    )

    resultado = (
        _enviar_payload_push_admin_por_tenant(
            db=db,
            tenant_slug=tenant_slug,
            payload=payload_serializado,
        )
    )

    enviadas = int(
        resultado.get(
            "enviadas",
            0,
        )
        or 0
    )

    falhas = int(
        resultado.get(
            "falhas",
            0,
        )
        or 0
    )

    desativadas = int(
        resultado.get(
            "desativadas",
            0,
        )
        or 0
    )

    falhas_transitorias = max(
        0,
        falhas - desativadas,
    )

    if (
        enviadas == 0
        and falhas_transitorias > 0
    ):
        raise RuntimeError(
            "Falha temporaria ao entregar Push."
        )

    return resultado


def notificar_cancelamento_agendamento_admin(
    db: Session,
    agendamento: models.Agendamento,
) -> dict:
    tenant_slug = str(
        getattr(
            agendamento,
            "barbearia_slug",
            "",
        )
        or ""
    ).strip()

    cliente = str(
        getattr(
            agendamento,
            "cliente_nome",
            "",
        )
        or "Cliente"
    ).strip()

    servico = str(
        getattr(
            agendamento,
            "servico",
            "",
        )
        or "Servico"
    ).strip()

    horario = str(
        getattr(
            agendamento,
            "horario",
            "",
        )
        or ""
    ).strip()

    data_formatada = (
        _formatar_data_agendamento(
            getattr(
                agendamento,
                "data",
                None,
            )
        )
    )

    motivo = str(
        getattr(
            agendamento,
            "motivo_cancelamento",
            "",
        )
        or ""
    ).strip()

    corpo = (
        f"{cliente} cancelou {servico}"
    )

    if data_formatada and horario:
        corpo += (
            f" de {data_formatada}"
            f" as {horario}."
        )
    else:
        corpo += "."

    if motivo:
        corpo += f" Motivo: {motivo}."

    payload = json.dumps(
        {
            "title":
                "Agendamento cancelado",
            "body":
                corpo,
            "url": (
                "./admin.html"
                "?tenant="
                f"{quote(tenant_slug)}"
                "&secao=secao-agenda"
            ),
            "tag": (
                "bitsagenda-cancelamento-"
                f"{getattr(agendamento, 'id', 'novo')}"
            ),
            "renotify": True,
            "data": {
                "tipo":
                    "cancelamento_agendamento",
                "agendamento_id":
                    getattr(
                        agendamento,
                        "id",
                        None,
                    ),
                "tenant_slug":
                    tenant_slug,
            },
        },
        ensure_ascii=False,
    )

    return _enviar_payload_push_admin(
        db=db,
        agendamento=agendamento,
        payload=payload,
    )

def notificar_confirmacao_presenca_admin(
    db: Session,
    agendamento: models.Agendamento,
) -> dict:
    tenant_slug = str(
        getattr(
            agendamento,
            "barbearia_slug",
            "",
        )
        or ""
    ).strip()

    cliente = str(
        getattr(
            agendamento,
            "cliente_nome",
            "",
        )
        or "Cliente"
    ).strip()

    servico = str(
        getattr(
            agendamento,
            "servico",
            "",
        )
        or "Servico"
    ).strip()

    horario = str(
        getattr(
            agendamento,
            "horario",
            "",
        )
        or ""
    ).strip()

    data_formatada = (
        _formatar_data_agendamento(
            getattr(
                agendamento,
                "data",
                None,
            )
        )
    )

    corpo = (
        f"{cliente} confirmou presenca"
        f" para {servico}"
    )

    if data_formatada and horario:
        corpo += (
            f" em {data_formatada}"
            f" as {horario}."
        )
    else:
        corpo += "."

    payload = json.dumps(
        {
            "title":
                "Presenca confirmada",
            "body":
                corpo,
            "url": (
                "./admin.html"
                "?tenant="
                f"{quote(tenant_slug)}"
                "&secao=secao-agenda"
            ),
            "tag": (
                "bitsagenda-confirmacao-presenca-"
                f"{getattr(agendamento, 'id', 'novo')}"
            ),
            "renotify": True,
            "data": {
                "tipo":
                    "confirmacao_presenca",
                "agendamento_id":
                    getattr(
                        agendamento,
                        "id",
                        None,
                    ),
                "tenant_slug":
                    tenant_slug,
            },
        },
        ensure_ascii=False,
    )

    return _enviar_payload_push_admin(
        db=db,
        agendamento=agendamento,
        payload=payload,
    )

def notificar_reagendamento_agendamento_admin(
    db: Session,
    agendamento: models.Agendamento,
    data_anterior,
    horario_anterior: str,
) -> dict:
    tenant_slug = str(
        getattr(
            agendamento,
            "barbearia_slug",
            "",
        )
        or ""
    ).strip()

    cliente = str(
        getattr(
            agendamento,
            "cliente_nome",
            "",
        )
        or "Cliente"
    ).strip()

    servico = str(
        getattr(
            agendamento,
            "servico",
            "",
        )
        or "Servico"
    ).strip()

    data_antiga = _formatar_data_agendamento(
        data_anterior
    )

    horario_antigo = str(
        horario_anterior
        or ""
    ).strip()

    data_nova = _formatar_data_agendamento(
        getattr(
            agendamento,
            "data",
            None,
        )
    )

    horario_novo = str(
        getattr(
            agendamento,
            "horario",
            "",
        )
        or ""
    ).strip()

    corpo = (
        f"{cliente} reagendou {servico}."
    )

    if data_antiga and horario_antigo:
        corpo += (
            f" Antes: {data_antiga}"
            f" as {horario_antigo}."
        )

    if data_nova and horario_novo:
        corpo += (
            f" Novo horario: {data_nova}"
            f" as {horario_novo}."
        )

    payload = json.dumps(
        {
            "title":
                "Agendamento reagendado",
            "body":
                corpo,
            "url": (
                "./admin.html"
                "?tenant="
                f"{quote(tenant_slug)}"
                "&secao=secao-agenda"
            ),
            "tag": (
                "bitsagenda-reagendamento-"
                f"{getattr(agendamento, 'id', 'novo')}"
            ),
            "renotify": True,
            "data": {
                "tipo":
                    "reagendamento_agendamento",
                "agendamento_id":
                    getattr(
                        agendamento,
                        "id",
                        None,
                    ),
                "tenant_slug":
                    tenant_slug,
            },
        },
        ensure_ascii=False,
    )

    return _enviar_payload_push_admin(
        db=db,
        agendamento=agendamento,
        payload=payload,
    )
