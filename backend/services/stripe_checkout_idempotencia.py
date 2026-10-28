"""
Chaves de idempotencia das tentativas de checkout Stripe.

BITSAGENDA_STRIPE_CHECKOUT_IDEMPOTENCIA_V1

Funcao pura: nao consulta banco nem realiza operacoes Stripe.

A mesma tentativa deve manter os mesmos parametros de
checkout durante qualquer repeticao. Este modulo gera
a chave, mas nao substitui a validacao do payload.
"""

import hashlib
import re


def gerar_chave_idempotencia_checkout(
    *,
    barbearia_id,
    tentativa_id,
):
    """
    Gera uma chave estavel por empresa e tentativa.

    O prefixo versionado diferencia este contrato
    de outras operacoes da integracao Stripe.
    """
    if (
        not isinstance(barbearia_id, int)
        or isinstance(barbearia_id, bool)
        or barbearia_id <= 0
    ):
        raise ValueError("Identificador da empresa invalido.")

    if not isinstance(tentativa_id, str):
        raise ValueError("Identificador da tentativa invalido.")

    if (
        not tentativa_id
        or len(tentativa_id) > 64
        or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]*",
            tentativa_id,
            flags=re.ASCII,
        )
    ):
        raise ValueError("Formato da tentativa invalido.")

    identificador = (
        "bitsagenda:stripe:checkout:create:v1:"
        f"{barbearia_id}:{tentativa_id}"
    )

    resumo = hashlib.sha256(
        identificador.encode("utf-8")
    ).hexdigest()

    return f"bitsagenda-checkout-v1-{resumo}"
