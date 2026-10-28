"""
Conferencia de uma reserva Stripe ja persistida.

BITSAGENDA_STRIPE_RESERVA_CONFERENCIA_V1

Funcao pura, sem acesso ao banco ou Stripe.
Compatibilidade nao autoriza criar outro checkout.
"""

import hmac
import re


def conferir_reserva_checkout_existente(
    *,
    reserva,
    barbearia_id,
    tentativa_id,
    payload_fingerprint,
):
    """
    Possiveis decisoes:
      reutilizacao_compativel
      recuperar_sessao
      aguardar_reconciliacao
      bloquear

    Uma reserva no estado reservado pode representar
    uma chamada Stripe ainda em andamento.
    Nenhuma decisao autoriza uma nova chamada de criacao.
    """
    if reserva is None:
        return "bloquear"

    if (
        not isinstance(barbearia_id, int)
        or isinstance(barbearia_id, bool)
        or barbearia_id <= 0
    ):
        return "bloquear"

    if (
        not isinstance(tentativa_id, str)
        or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",
            tentativa_id,
            flags=re.ASCII,
        )
    ):
        return "bloquear"

    if (
        not isinstance(payload_fingerprint, str)
        or not re.fullmatch(
            r"[0-9a-f]{64}",
            payload_fingerprint,
            flags=re.ASCII,
        )
    ):
        return "bloquear"

    empresa_local = getattr(reserva, "barbearia_id", None)
    tentativa_local = getattr(reserva, "tentativa_id", None)
    fingerprint_local = getattr(
        reserva, "payload_fingerprint", None
    )

    if (
        not isinstance(empresa_local, int)
        or isinstance(empresa_local, bool)
        or empresa_local != barbearia_id
        or tentativa_local != tentativa_id
    ):
        return "bloquear"

    if (
        not isinstance(fingerprint_local, str)
        or not re.fullmatch(
            r"[0-9a-f]{64}",
            fingerprint_local,
            flags=re.ASCII,
        )
        or not hmac.compare_digest(
            fingerprint_local, payload_fingerprint
        )
    ):
        return "bloquear"

    estado = getattr(reserva, "estado", None)
    sessao = getattr(
        reserva, "stripe_checkout_session_id", None
    )

    if estado == "reservado" and sessao is None:
        return "reutilizacao_compativel"

    if (
        estado == "sessao_criada"
        and isinstance(sessao, str)
        and sessao.startswith("cs_")
        and sessao == sessao.strip()
        and len(sessao) > 3
    ):
        return "recuperar_sessao"

    if estado in ("sessao_criada", "concluida"):
        return "aguardar_reconciliacao"

    return "bloquear"
