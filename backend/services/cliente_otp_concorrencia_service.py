
"""Bloqueio transacional para reserva de solicitacoes OTP."""

import hashlib

from sqlalchemy import text


def calcular_chave_bloqueio_otp(*, tenant_slug, telefone):
    """Produz chave assinada de 64 bits, sem expor dados pessoais."""

    if not (
        isinstance(tenant_slug, str)
        and tenant_slug.strip()
        and isinstance(telefone, str)
        and telefone.strip()
    ):
        raise ValueError("Contexto do bloqueio OTP invalido.")

    partes = (
        "bitsagenda-otp-request-lock-v1",
        tenant_slug,
        telefone,
    )

    dados = b"".join(
        len(parte.encode("utf-8")).to_bytes(4, "big")
        + parte.encode("utf-8")
        for parte in partes
    )

    resumo = hashlib.sha256(dados).digest()

    return int.from_bytes(
        resumo[:8],
        byteorder="big",
        signed=True,
    )


def adquirir_bloqueio_solicitacao_otp(
    *,
    db,
    tenant_slug,
    telefone,
):
    """Bloqueia o par tenant/telefone ate commit ou rollback.

    Deve ser chamado antes de consultar o limite e dentro
    da mesma transacao que persiste o desafio.

    Rejeita bancos sem advisory lock transacional compativel.
    """

    bind = db.get_bind()

    if bind is None or bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Reserva concorrente OTP exige PostgreSQL."
        )

    chave = calcular_chave_bloqueio_otp(
        tenant_slug=tenant_slug,
        telefone=telefone,
    )

    db.execute(
        text("SELECT pg_advisory_xact_lock(:lock_key)"),
        {"lock_key": chave},
    )

    return chave
