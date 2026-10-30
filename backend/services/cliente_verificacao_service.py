"""
Primitivas de verificacao OTP dos clientes do BitsAgenda OS.

Este modulo nao envia mensagens, nao acessa banco de dados
e nao concede autorizacao de consulta.
"""

import hashlib
import hmac
import secrets


def gerar_codigo_otp() -> str:
    """Gera um codigo numerico de seis digitos."""

    return f"{secrets.randbelow(1_000_000):06d}"


def calcular_hash_otp(
    *,
    codigo: str,
    tenant_slug: str,
    telefone: str,
    desafio_id: str,
    chave_secreta: str,
) -> str:
    """Calcula HMAC vinculado ao contexto do desafio."""

    if not (
        isinstance(codigo, str)
        and len(codigo) == 6
        and codigo.isascii()
        and codigo.isdecimal()
    ):
        raise ValueError("Codigo OTP invalido.")

    campos = (
        tenant_slug,
        telefone,
        desafio_id,
        chave_secreta,
    )

    if not all(
        isinstance(campo, str) and campo.strip()
        for campo in campos
    ):
        raise ValueError("Contexto OTP incompleto.")

    # A codificacao com comprimento impede ambiguidade
    # entre combinacoes diferentes de campos.
    partes = (
        "bitsagenda-cliente-otp-v1",
        tenant_slug,
        telefone,
        desafio_id,
        codigo,
    )

    mensagem = b"".join(
        len(parte.encode("utf-8")).to_bytes(4, "big")
        + parte.encode("utf-8")
        for parte in partes
    )

    return hmac.new(
        chave_secreta.encode("utf-8"),
        mensagem,
        hashlib.sha256,
    ).hexdigest()


def verificar_codigo_otp(
    *,
    codigo: str,
    codigo_hash: str,
    tenant_slug: str,
    telefone: str,
    desafio_id: str,
    chave_secreta: str,
) -> bool:
    """Verifica o OTP sem comparacao direta de hashes."""

    if not (
        isinstance(codigo_hash, str)
        and len(codigo_hash) == 64
    ):
        return False

    try:
        esperado = calcular_hash_otp(
            codigo=codigo,
            tenant_slug=tenant_slug,
            telefone=telefone,
            desafio_id=desafio_id,
            chave_secreta=chave_secreta,
        )
    except (ValueError, TypeError):
        return False

    return hmac.compare_digest(
        esperado,
        codigo_hash,
    )

def desafio_otp_pode_ser_verificado(
    *,
    agora,
    expira_em,
    tentativas,
    usado_em=None,
    bloqueado_em=None,
) -> bool:
    """Verifica se o estado do desafio permite conferir o OTP.

    Esta funcao nao valida o codigo nem concede autorizacao.
    O controle atomico de tentativas e uso unico deve ser
    implementado na camada de persistencia.
    """

    from datetime import datetime, timezone

    if not isinstance(agora, datetime):
        return False

    if not isinstance(expira_em, datetime):
        return False

    if agora.tzinfo is None or agora.utcoffset() is None:
        if expira_em.tzinfo is not None and expira_em.utcoffset() is not None:
            return False
    elif expira_em.tzinfo is None or expira_em.utcoffset() is None:
        return False

    if not isinstance(tentativas, int) or isinstance(tentativas, bool):
        return False

    if tentativas < 0 or tentativas >= 5:
        return False

    if usado_em is not None or bloqueado_em is not None:
        return False

    return agora < expira_em
