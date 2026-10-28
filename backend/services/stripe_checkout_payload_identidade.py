"""
Identidade dos parametros de criacao do checkout Stripe.

BITSAGENDA_STRIPE_CHECKOUT_PAYLOAD_IDENTIDADE_V1

Funcao pura. Nao consulta banco e nao chama Stripe.

O fingerprint deve ser persistido por tentativa antes
de integrar repeticoes reais de Session.create.

Uma mesma chave de idempotencia nunca deve ser usada
com payload comercial divergente.
"""

import hashlib
import hmac
import json
import re


def gerar_fingerprint_checkout(
    *,
    barbearia_id,
    tentativa_id,
    plano_codigo,
    periodicidade,
    stripe_price_id,
    stripe_customer_id,
):
    """
    Identifica uma combinacao imutavel de parametros.

    Customer pode ser None somente quando o checkout
    for iniciado sem cliente Stripe previamente criado.

    O resultado nao comprova pagamento, nao concede
    acesso e nao autoriza novas contratacoes.
    """
    if (
        not isinstance(barbearia_id, int)
        or isinstance(barbearia_id, bool)
        or barbearia_id <= 0
    ):
        raise ValueError("Empresa invalida.")

    if (
        not isinstance(tentativa_id, str)
        or len(tentativa_id) > 64
        or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]*",
            tentativa_id,
            flags=re.ASCII,
        )
    ):
        raise ValueError("Tentativa invalida.")

    for nome, valor in (
        ("plano_codigo", plano_codigo),
        ("periodicidade", periodicidade),
    ):
        if (
            not isinstance(valor, str)
            or len(valor) > 64
            or not re.fullmatch(
                r"[a-z0-9][a-z0-9_-]*",
                valor,
                flags=re.ASCII,
            )
        ):
            raise ValueError(f"{nome} invalido.")

    if (
        not isinstance(stripe_price_id, str)
        or len(stripe_price_id) > 255
        or not re.fullmatch(
            r"price_[A-Za-z0-9_]+",
            stripe_price_id,
            flags=re.ASCII,
        )
    ):
        raise ValueError("Stripe Price ID invalido.")

    if stripe_customer_id is not None:
        if (
            not isinstance(stripe_customer_id, str)
            or len(stripe_customer_id) > 255
            or not re.fullmatch(
                r"cus_[A-Za-z0-9_]+",
                stripe_customer_id,
                flags=re.ASCII,
            )
        ):
            raise ValueError("Stripe Customer ID invalido.")

    payload = {
        "versao": 1,
        "operacao": "checkout.session.create",
        "barbearia_id": barbearia_id,
        "tentativa_id": tentativa_id,
        "plano_codigo": plano_codigo,
        "periodicidade": periodicidade,
        "stripe_price_id": stripe_price_id,
        "stripe_customer_id": stripe_customer_id,
    }

    canonico = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
    )

    return hashlib.sha256(
        canonico.encode("utf-8")
    ).hexdigest()


def conferir_fingerprint_checkout(
    *,
    fingerprint_esperado,
    fingerprint_recebido,
):
    """
    Compara fingerprints sem alterar estado persistido.
    """
    if not isinstance(fingerprint_esperado, str):
        return False

    if not isinstance(fingerprint_recebido, str):
        return False

    if not re.fullmatch(
        r"[0-9a-f]{64}",
        fingerprint_esperado,
        flags=re.ASCII,
    ):
        return False

    if not re.fullmatch(
        r"[0-9a-f]{64}",
        fingerprint_recebido,
        flags=re.ASCII,
    ):
        return False

    return hmac.compare_digest(
        fingerprint_esperado,
        fingerprint_recebido,
    )
