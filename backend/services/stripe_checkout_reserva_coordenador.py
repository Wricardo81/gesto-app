"""Coordenacao pura de recuperacao de checkout Stripe.

Nao consulta rede, nao altera registros e nao autoriza nova criacao.
A verificacao remota deve acontecer fora deste servico.
"""

import re
from types import SimpleNamespace

from services.stripe_checkout_reserva_validacao_remota import (
    validar_checkout_reservado_para_recuperacao,
)


def decidir_recuperacao_snapshot_checkout(
    *,
    barbearia,
    snapshot,
    payload_fingerprint_esperado,
    sessao_remota,
):
    """Retorna (decisao, url), sempre sem efeitos colaterais.

    O fingerprint esperado deve ter sido construido com a
    tentativa persistida, nao com uma nova tentativa UUID.
    """
    bloqueado = ("bloquear", None)

    if barbearia is None or not isinstance(snapshot, dict):
        return bloqueado

    empresa_id = getattr(barbearia, "id", None)
    if (
        not isinstance(empresa_id, int)
        or isinstance(empresa_id, bool)
        or empresa_id <= 0
        or snapshot.get("barbearia_id") != empresa_id
    ):
        return bloqueado

    tentativa = snapshot.get("tentativa_id")
    fingerprint = snapshot.get("payload_fingerprint")

    if (
        not isinstance(tentativa, str)
        or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}",
            tentativa,
            flags=re.ASCII,
        )
        or not isinstance(fingerprint, str)
        or not re.fullmatch(r"[0-9a-f]{64}", fingerprint)
        or not isinstance(payload_fingerprint_esperado, str)
        or fingerprint != payload_fingerprint_esperado
    ):
        return bloqueado

    if snapshot.get("estado") != "sessao_criada":
        return ("aguardar_reconciliacao", None)

    reserva = SimpleNamespace(
        barbearia_id=empresa_id,
        tentativa_id=tentativa,
        payload_fingerprint=fingerprint,
        estado=snapshot["estado"],
        stripe_checkout_session_id=snapshot.get(
            "stripe_checkout_session_id"
        ),
    )

    return validar_checkout_reservado_para_recuperacao(
        barbearia=barbearia,
        reserva=reserva,
        sessao_remota=sessao_remota,
    )
