from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import models
from database import SessaoLocal
from security import obter_contexto_usuario_logado
from settings import settings


router = APIRouter()


@router.get("/api/push/public-key")
def obter_chave_publica_push():
    if not settings.vapid_public_key:
        raise HTTPException(
            status_code=503,
            detail="Web Push ainda nao esta configurado.",
        )

    return {
        "public_key": settings.vapid_public_key,
    }


def get_db():
    db = SessaoLocal()

    try:
        yield db
    finally:
        db.close()


def resolver_tenant_id_push(
    contexto_usuario: dict,
    db: Session,
) -> int:
    tenant_id = contexto_usuario.get("tenant_id")

    if tenant_id:
        return int(tenant_id)

    tenant_slug = contexto_usuario.get("tenant_slug")

    if not tenant_slug:
        raise HTTPException(
            status_code=403,
            detail="Tenant invalido para esta sessao.",
        )

    tenant = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.slug
            == tenant_slug
        )
        .first()
    )

    if not tenant:
        raise HTTPException(
            status_code=403,
            detail="Tenant invalido para esta sessao.",
        )

    return int(tenant.id)


class ChavesPush(BaseModel):
    p256dh: str = Field(min_length=1)
    auth: str = Field(min_length=1)


class RegistrarPushSubscription(BaseModel):
    endpoint: str = Field(min_length=1)
    keys: ChavesPush
    contexto: str = Field(pattern="^(admin|cliente|saas)$")


class RemoverPushSubscription(BaseModel):
    endpoint: str = Field(min_length=1)


@router.post("/api/push/subscriptions")
def registrar_push_subscription(
    dados: RegistrarPushSubscription,
    request: Request,
    db: Session = Depends(get_db),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    tenant_id = resolver_tenant_id_push(
        contexto_usuario,
        db,
    )

    agora = datetime.now(
        UTC
    ).replace(tzinfo=None)

    registro = (
        db.query(models.PushSubscription)
        .filter(
            models.PushSubscription.endpoint
            == dados.endpoint
        )
        .first()
    )

    user_agent = request.headers.get(
        "user-agent"
    )

    if registro:
        if registro.barbearia_id != tenant_id:
            raise HTTPException(
                status_code=409,
                detail=(
                    "Esta inscricao Push ja pertence "
                    "a outro tenant."
                ),
            )

        registro.p256dh = dados.keys.p256dh
        registro.auth = dados.keys.auth
        registro.contexto = dados.contexto
        registro.user_agent = user_agent
        registro.ativo = True
        registro.atualizado_em = agora

        criado = False
    else:
        registro = models.PushSubscription(
            barbearia_id=tenant_id,
            endpoint=dados.endpoint,
            p256dh=dados.keys.p256dh,
            auth=dados.keys.auth,
            contexto=dados.contexto,
            user_agent=user_agent,
            ativo=True,
            criado_em=agora,
            atualizado_em=agora,
        )

        db.add(registro)
        criado = True

    db.commit()
    db.refresh(registro)

    return {
        "ok": True,
        "criado": criado,
        "subscription": {
            "id": registro.id,
            "contexto": registro.contexto,
            "ativo": registro.ativo,
        },
    }


@router.delete("/api/push/subscriptions")
def remover_push_subscription(
    dados: RemoverPushSubscription,
    db: Session = Depends(get_db),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    tenant_id = resolver_tenant_id_push(
        contexto_usuario,
        db,
    )

    registro = (
        db.query(models.PushSubscription)
        .filter(
            models.PushSubscription.endpoint
            == dados.endpoint,
            models.PushSubscription.barbearia_id
            == tenant_id,
        )
        .first()
    )

    if not registro:
        return {
            "ok": True,
            "removido": False,
        }

    registro.ativo = False
    registro.atualizado_em = datetime.now(
        UTC
    ).replace(tzinfo=None)

    db.commit()

    return {
        "ok": True,
        "removido": True,
    }
