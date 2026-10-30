
"""Verificacao OTP de clientes do BitsAgenda OS."""

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import SessaoLocal
from settings import get_settings
from services.cliente_verificacao_service import (
    verificar_otp_e_criar_sessao_cliente,
)
from routers.agendamento_router import normalizar_telefone_cliente


router = APIRouter()


def get_db():
    db = SessaoLocal()
    try:
        yield db
    finally:
        db.close()


class ConfirmacaoOTPCliente(BaseModel):
    telefone: str = Field(min_length=1, max_length=32)
    desafio_id: str = Field(min_length=1, max_length=64)
    codigo: str = Field(min_length=6, max_length=6)


@router.post(
    "/api/{tenant_slug}/cliente/verificacao/confirmar"
)
def confirmar_otp_cliente(
    tenant_slug: str,
    dados: ConfirmacaoOTPCliente,
    db: Session = Depends(get_db),
):
    telefone = normalizar_telefone_cliente(dados.telefone)

    if not telefone:
        raise HTTPException(
            status_code=422,
            detail="Telefone invalido.",
        )

    chave = get_settings().cliente_otp_secret_key

    if not chave:
        raise HTTPException(
            status_code=503,
            detail="Verificacao indisponivel.",
        )

    agora = datetime.now(UTC).replace(tzinfo=None)

    try:
        token = verificar_otp_e_criar_sessao_cliente(
            db=db,
            tenant_slug=tenant_slug,
            telefone=telefone,
            desafio_id=dados.desafio_id,
            codigo=dados.codigo,
            chave_secreta=chave,
            agora=agora,
        )

        # Tentativas incorretas precisam ser persistidas.
        # Desafios consumidos e sessoes sao gravados juntos.
        db.commit()

    except Exception:
        db.rollback()
        raise

    if not token:
        raise HTTPException(
            status_code=400,
            detail="Codigo invalido ou expirado.",
        )

    return {
        "token": token,
        "token_type": "bearer",
        "expires_in": 1800,
    }
