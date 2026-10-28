"""
Identidade completa dos parametros do Checkout Stripe.

BITSAGENDA_STRIPE_PAYLOAD_COMPLETO_V1

Funcao pura: nao chama Stripe, nao consulta banco e
nao modifica o dicionario recebido.

O fingerprint completo deve ser persistido e
comparado antes de reutilizar uma chave idempotente.

O contrato comercial anterior permanece separado.
"""

from copy import deepcopy
import hashlib
import json
import re


def preparar_payload_checkout_tentativa(
    *,
    parametros_checkout,
    tentativa_id,
):
    """
    Insere tentativa_id nas duas areas de metadata.

    Preserva os demais parametros originais.
    Rejeita metadata conflitante ou malformada.
    """
    if (
        not isinstance(tentativa_id, str)
        or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",
            tentativa_id,
            flags=re.ASCII,
        )
    ):
        raise ValueError("Tentativa invalida.")

    if not isinstance(parametros_checkout, dict):
        raise ValueError("Payload invalido.")

    if not parametros_checkout:
        raise ValueError("Payload vazio.")

    try:
        copia = deepcopy(parametros_checkout)
    except Exception as erro:
        raise ValueError("Payload nao copiavel.") from erro

    metadata = copia.get("metadata")
    assinatura = copia.get("subscription_data")

    if not isinstance(metadata, dict):
        raise ValueError("Metadata do checkout invalida.")

    if not isinstance(assinatura, dict):
        raise ValueError("Dados da assinatura invalidos.")

    metadata_assinatura = assinatura.get("metadata")

    if not isinstance(metadata_assinatura, dict):
        raise ValueError("Metadata da assinatura invalida.")

    for campos in (metadata, metadata_assinatura):
        anterior = campos.get("tentativa_id")

        if anterior is not None and anterior != tentativa_id:
            raise ValueError("Identidade de tentativa conflitante.")

        campos["tentativa_id"] = tentativa_id

    return copia


def gerar_fingerprint_payload_checkout(
    *,
    parametros_checkout,
):
    """
    Calcula SHA-256 da representacao canonica do
    payload completo, incluindo todas as chaves.

    Nao registra valores, credenciais ou dados pessoais.

    Valores nao serializaveis sao rejeitados para evitar
    fingerprints inconsistentes.
    """
    if not isinstance(parametros_checkout, dict):
        raise ValueError("Payload invalido.")

    if not parametros_checkout:
        raise ValueError("Payload vazio.")

    try:
        canonico = json.dumps(
            parametros_checkout,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        )
    except (TypeError, ValueError, OverflowError) as erro:
        raise ValueError("Payload nao canonico.") from erro

    return hashlib.sha256(
        canonico.encode("utf-8")
    ).hexdigest()
