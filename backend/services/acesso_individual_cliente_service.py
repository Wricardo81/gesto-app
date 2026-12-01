"""Credenciais temporarias para acesso individual a agendamentos.

Nao substitui a autenticacao OTP.
Nao autoriza automaticamente operacoes de escrita.
"""

import base64
import hashlib
import hmac
import json
import secrets
import time


VERSAO_CREDENCIAL = 1
VALIDADE_MAXIMA_SEGUNDOS = 3600


def _codificar(valor: bytes) -> str:
    return base64.urlsafe_b64encode(
        valor
    ).decode("ascii").rstrip("=")


def _decodificar(valor: str) -> bytes:
    if not isinstance(valor, str):
        raise ValueError("Credencial invalida.")

    if not valor or len(valor) > 4096:
        raise ValueError("Credencial invalida.")

    preenchimento = "=" * (-len(valor) % 4)

    try:
        return base64.b64decode(
            valor + preenchimento,
            altchars=b"-_",
            validate=True,
        )
    except (ValueError, Exception):
        raise ValueError("Credencial invalida.") from None


def _validar_chave(chave_secreta: str) -> bytes:
    if (
        not isinstance(chave_secreta, str)
        or len(chave_secreta.encode("utf-8")) < 32
    ):
        raise ValueError(
            "Chave de assinatura nao configurada."
        )

    return chave_secreta.encode("utf-8")


def gerar_credencial_acesso_individual(
    *,
    tenant_slug: str,
    codigo_publico: str,
    chave_secreta: str,
    validade_segundos: int = 900,
    agora: int | None = None,
) -> str:
    """Gera credencial temporaria vinculada a um agendamento."""

    chave = _validar_chave(chave_secreta)

    if (
        not isinstance(tenant_slug, str)
        or not tenant_slug.strip()
        or not isinstance(codigo_publico, str)
        or not codigo_publico.strip()
    ):
        raise ValueError("Escopo invalido.")

    if (
        type(validade_segundos) is not int
        or not 1 <= validade_segundos <= VALIDADE_MAXIMA_SEGUNDOS
    ):
        raise ValueError("Validade invalida.")

    instante = int(time.time()) if agora is None else agora

    if type(instante) is not int or instante < 0:
        raise ValueError("Instante invalido.")

    payload = {
        "v": VERSAO_CREDENCIAL,
        "tenant": tenant_slug,
        "agendamento": codigo_publico,
        "iat": instante,
        "exp": instante + validade_segundos,
        "nonce": secrets.token_urlsafe(16),
    }

    corpo = _codificar(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    )

    assinatura = _codificar(
        hmac.new(
            chave,
            corpo.encode("ascii"),
            hashlib.sha256,
        ).digest()
    )

    return f"{corpo}.{assinatura}"


def validar_credencial_acesso_individual(
    *,
    credencial: str,
    tenant_slug: str,
    codigo_publico: str,
    chave_secreta: str,
    agora: int | None = None,
) -> bool:
    """Valida assinatura, validade e escopo da credencial."""

    chave = _validar_chave(chave_secreta)

    if not isinstance(credencial, str):
        return False

    partes = credencial.split(".")

    if len(partes) != 2:
        return False

    corpo, assinatura_recebida = partes

    try:
        assinatura = _decodificar(
            assinatura_recebida
        )

        assinatura_esperada = hmac.new(
            chave,
            corpo.encode("ascii"),
            hashlib.sha256,
        ).digest()

        if not hmac.compare_digest(
            assinatura,
            assinatura_esperada,
        ):
            return False

        payload = json.loads(
            _decodificar(corpo).decode("utf-8")
        )

        instante = (
            int(time.time())
            if agora is None
            else agora
        )

        if type(instante) is not int or instante < 0:
            return False

        return (
            isinstance(payload, dict)
            and type(payload.get("v")) is int
            and payload["v"] == VERSAO_CREDENCIAL
            and payload.get("tenant") == tenant_slug
            and payload.get("agendamento") == codigo_publico
            and type(payload.get("iat")) is int
            and type(payload.get("exp")) is int
            and payload["iat"] <= instante < payload["exp"]
            and 0 < payload["exp"] - payload["iat"]
                <= VALIDADE_MAXIMA_SEGUNDOS
            and isinstance(payload.get("nonce"), str)
            and bool(payload["nonce"])
        )

    except (
        ValueError,
        TypeError,
        UnicodeError,
        KeyError,
        OverflowError,
    ):
        return False
