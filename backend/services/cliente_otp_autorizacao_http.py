"""Autorizacao HTTP para sessoes OTP de clientes."""

from datetime import datetime, timezone

from fastapi import HTTPException

from settings import get_settings
from services.cliente_verificacao_service import (
    validar_sessao_verificada_cliente,
)


def exigir_sessao_otp_cliente(
    *,
    db,
    tenant_slug: str,
    telefone: str,
    autorizacao: str | None,
) -> None:
    """Exige sessao OTP valida para um tenant e telefone."""

    credencial = (autorizacao or "").strip()
    partes = credencial.split()

    if (
        len(partes) != 2
        or partes[0].lower() != "bearer"
        or not partes[1]
    ):
        raise HTTPException(
            status_code=401,
            detail="Verificacao do cliente necessaria.",
        )

    chave_secreta = get_settings().cliente_otp_secret_key

    if not chave_secreta:
        raise HTTPException(
            status_code=503,
            detail="Autenticacao indisponivel.",
        )

    sessao_valida = validar_sessao_verificada_cliente(
        db=db,
        tenant_slug=tenant_slug,
        telefone=telefone,
        token=partes[1],
        chave_secreta=chave_secreta,
        agora=datetime.now(timezone.utc).replace(tzinfo=None),
    )

    if not sessao_valida:
        raise HTTPException(
            status_code=401,
            detail="Sessao do cliente invalida ou expirada.",
        )
