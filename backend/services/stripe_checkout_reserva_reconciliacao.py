"""
Contrato conservador de reconciliacao Stripe.

BITSAGENDA_STRIPE_RESERVA_RECONCILIACAO_V1

Recebe um retrato de dados remotos previamente obtidos
por uma camada confiavel. Nao consulta a API Stripe.

Nenhum retorno autoriza nova Session.create, libera
assinatura ou confirma pagamento.
"""

import re


def decidir_reconciliacao_checkout(
    *,
    barbearia_id,
    tentativa_id,
    sessao_remota,
    sessao_id_esperada=None,
):
    """
    Decisoes possiveis:

    investigacao_pendente:
        Nenhuma evidencia remota suficiente.

    recuperar_sessao_existente:
        Sessao open e identidade correspondente.

    verificar_assinatura:
        Sessao complete; assinatura ainda deve ser validada.

    reconciliacao_manual:
        Sessao expired nao prova ausencia de assinatura.

    bloquear:
        Dados invalidos, divergentes ou inesperados.
    """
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

    if sessao_id_esperada is not None:
        if (
            not isinstance(sessao_id_esperada, str)
            or not re.fullmatch(
                r"cs_[A-Za-z0-9_]+",
                sessao_id_esperada,
                flags=re.ASCII,
            )
            or len(sessao_id_esperada) > 255
        ):
            return "bloquear"

    if sessao_remota is None:
        return "investigacao_pendente"

    if not isinstance(sessao_remota, dict):
        return "bloquear"

    sessao_id = sessao_remota.get("id")
    status = sessao_remota.get("status")
    modo = sessao_remota.get("mode")
    metadata = sessao_remota.get("metadata")

    if (
        not isinstance(sessao_id, str)
        or len(sessao_id) > 255
        or not re.fullmatch(
            r"cs_[A-Za-z0-9_]+",
            sessao_id,
            flags=re.ASCII,
        )
    ):
        return "bloquear"

    if (
        sessao_id_esperada is not None
        and sessao_id != sessao_id_esperada
    ):
        return "bloquear"

    if modo != "subscription":
        return "bloquear"

    if not isinstance(metadata, dict):
        return "bloquear"

    if (
        metadata.get("barbearia_id") != str(barbearia_id)
        or metadata.get("tentativa_id") != tentativa_id
    ):
        return "bloquear"

    if status == "open":
        return "recuperar_sessao_existente"

    if status == "complete":
        return "verificar_assinatura"

    if status == "expired":
        return "reconciliacao_manual"

    return "bloquear"
