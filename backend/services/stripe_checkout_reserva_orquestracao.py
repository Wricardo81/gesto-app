"""Orquestracao conservadora de recuperacao Stripe.

Nao cria checkout, nao confirma pagamento e nao altera banco.
A consulta remota e fornecida explicitamente pelo chamador.
"""

import re

from services.stripe_checkout_reserva_snapshot import (
    consultar_snapshot_reserva_checkout,
)
from services.stripe_checkout_reserva_coordenador import (
    decidir_recuperacao_snapshot_checkout,
)


def recuperar_checkout_reservado(
    *,
    abrir_sessao,
    db_comercial,
    tabela,
    barbearia,
    payload_fingerprint_esperado,
    consultar_sessao_remota,
):
    """Retorna (decisao, url) sem iniciar nova contratacao."""
    bloqueado = ("bloquear", None)

    empresa_id = getattr(barbearia, "id", None)

    if (
        not isinstance(empresa_id, int)
        or isinstance(empresa_id, bool)
        or empresa_id <= 0
        or not callable(consultar_sessao_remota)
    ):
        return bloqueado

    situacao, snapshot = consultar_snapshot_reserva_checkout(
        abrir_sessao=abrir_sessao,
        db_comercial=db_comercial,
        tabela=tabela,
        barbearia_id=empresa_id,
    )

    if situacao != "reserva_encontrada":
        return situacao, None

    # Preflight local: nunca consultar Stripe para identidade divergente.
    decisao, _ = decidir_recuperacao_snapshot_checkout(
        barbearia=barbearia,
        snapshot=snapshot,
        payload_fingerprint_esperado=payload_fingerprint_esperado,
        sessao_remota=None,
    )

    if decisao != "investigacao_pendente":
        return decisao, None

    sessao_id = snapshot.get("stripe_checkout_session_id")

    if (
        not isinstance(sessao_id, str)
        or len(sessao_id) > 255
        or not re.fullmatch(
            r"cs_[A-Za-z0-9_]+",
            sessao_id,
            flags=re.ASCII,
        )
    ):
        return bloqueado

    # V?nculo comercial conflitante deve bloquear ANTES da rede.
    comercial_id = getattr(
        barbearia, "stripe_checkout_session_id", None
    )

    if comercial_id is not None and comercial_id != sessao_id:
        return bloqueado

    try:
        remota = consultar_sessao_remota(sessao_id)
    except Exception:
        # Resultado desconhecido: nao recriar sessao.
        return "investigacao_pendente", None

    return decidir_recuperacao_snapshot_checkout(
        barbearia=barbearia,
        snapshot=snapshot,
        payload_fingerprint_esperado=payload_fingerprint_esperado,
        sessao_remota=remota,
    )
