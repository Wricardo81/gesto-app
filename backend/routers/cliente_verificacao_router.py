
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


# Solicitacao OTP do cliente.
# A protecao atomica contra concorrencia sera adicionada
# antes de habilitar o fluxo de entrega em producao.

import secrets
from datetime import timedelta

from models import DesafioVerificacaoCliente
from services.cliente_verificacao_service import (
    gerar_codigo_otp,
    calcular_hash_otp,
)
from services.cliente_otp_solicitacao_service import (
    avaliar_limite_solicitacao_otp,
)
from services import cliente_otp_delivery_service
from services.cliente_otp_concorrencia_service import (
    adquirir_bloqueio_solicitacao_otp,
)


class SolicitacaoOTPCliente(BaseModel):
    telefone: str = Field(min_length=1, max_length=32)


@router.post(
    "/api/{tenant_slug}/cliente/verificacao/solicitar"
)
def solicitar_otp_cliente(
    tenant_slug: str,
    dados: SolicitacaoOTPCliente,
    db: Session = Depends(get_db),
):
    telefone = normalizar_telefone_cliente(dados.telefone)

    if not telefone:
        raise HTTPException(
            status_code=422,
            detail="Telefone invalido.",
        )

    configuracao = get_settings()

    chave = configuracao.cliente_otp_secret_key
    access_token = configuracao.whatsapp_access_token
    phone_number_id = configuracao.whatsapp_otp_phone_number_id
    template_name = configuracao.whatsapp_otp_template_name
    graph_version = configuracao.whatsapp_graph_api_version
    transport_mode = configuracao.whatsapp_transport_mode

    obrigatorios = (
        chave,
        access_token,
        phone_number_id,
        template_name,
        graph_version,
    )

    if (
        not all(
            isinstance(valor, str) and valor.strip()
            for valor in obrigatorios
        )
        or not isinstance(transport_mode, str)
        or transport_mode.strip().lower() != "meta"
    ):
        raise HTTPException(
            status_code=503,
            detail="Verificacao indisponivel.",
        )

    agora = datetime.now(UTC).replace(tzinfo=None)

    # Serializa reservas do mesmo tenant e telefone no PostgreSQL.
    # O lock permanece ativo ate commit ou rollback.
    try:
        adquirir_bloqueio_solicitacao_otp(
            db=db,
            tenant_slug=tenant_slug,
            telefone=telefone,
        )
    except RuntimeError:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Verificacao indisponivel.",
        ) from None

    permitido, segundos_espera = avaliar_limite_solicitacao_otp(
        db=db,
        tenant_slug=tenant_slug,
        telefone=telefone,
        agora=agora,
    )

    if not permitido:
        # Libera imediatamente o advisory lock transacional.
        # Nenhuma alteracao deve ser persistida nesta tentativa.
        db.rollback()
        raise HTTPException(
            status_code=429,
            detail="Aguarde antes de solicitar outro codigo.",
            headers={
                "Retry-After": str(segundos_espera),
            },
        )

    desafio_id = secrets.token_hex(32)
    codigo = gerar_codigo_otp()

    codigo_hash = calcular_hash_otp(
        codigo=codigo,
        tenant_slug=tenant_slug,
        telefone=telefone,
        desafio_id=desafio_id,
        chave_secreta=chave,
    )

    desafio = DesafioVerificacaoCliente(
        barbearia_slug=tenant_slug,
        telefone_cliente=telefone,
        desafio_id=desafio_id,
        codigo_hash=codigo_hash,
        criado_em=agora,
        expira_em=agora + timedelta(minutes=5),
        tentativas=0,
        # Inutilizavel ate a confirmacao do aceite pela Meta.
        bloqueado_em=agora,
    )

    try:
        db.add(desafio)
        db.flush()

        # A reserva deve existir no banco antes do envio externo.
        db.commit()

        resultado = cliente_otp_delivery_service.enviar_otp_meta(
            access_token=access_token,
            phone_number_id=phone_number_id,
            telefone_destino=telefone,
            codigo=codigo,
            template_name=template_name,
            graph_api_version=graph_version,
            base_url=configuracao.whatsapp_graph_api_base_url,
            timeout_seconds=configuracao.whatsapp_http_timeout_seconds,
        )

        if not isinstance(resultado, dict) or not resultado.get("enviado"):
            raise RuntimeError("Envio OTP nao confirmado.")

        # Somente um envio aceito permite liberar o desafio.
        # Se este commit falhar, o bloqueio anterior permanece.
        desafio.bloqueado_em = None
        db.commit()

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=503,
            detail="Nao foi possivel solicitar o codigo.",
        ) from None

    return {
        "desafio_id": desafio_id,
        "expires_in": 300,
    }
