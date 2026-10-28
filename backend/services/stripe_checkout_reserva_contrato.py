"""
Contrato de transicoes da reserva de checkout Stripe.

BITSAGENDA_STRIPE_RESERVA_CONTRATO_V1

Funcao pura. A decisao precisa ser aplicada posteriormente
em transacao atomica, com verificacao da tentativa atual.

Nenhuma decisao confirma pagamento ou concede acesso.
"""


def decidir_transicao_reserva_checkout(
    *,
    estado_atual,
    tentativa_atual,
    tentativa_recebida,
    evento,
    recuperacao_autorizada=False,
):
    """
    Retorna uma acao, sem persistir modificacoes.

    Acoes:
      reservar
      reutilizar_reserva
      registrar_sessao
      reutilizar_sessao
      substituir_reserva
      bloquear
    """
    tentativa = str(tentativa_recebida or "").strip()

    if not tentativa:
        return "bloquear"

    if not isinstance(recuperacao_autorizada, bool):
        return "bloquear"

    evento = str(evento or "").strip().lower()
    estado = str(estado_atual or "").strip().lower()
    atual = str(tentativa_atual or "").strip()

    if estado_atual is None:
        if atual:
            return "bloquear"

        if evento == "solicitar":
            return "reservar"

        return "bloquear"

    if not atual:
        return "bloquear"

    mesma_tentativa = atual == tentativa

    if estado == "reservado":
        if evento == "solicitar":
            return "reutilizar_reserva" if mesma_tentativa else "bloquear"

        if evento == "sessao_criada":
            return "registrar_sessao" if mesma_tentativa else "bloquear"

        return "bloquear"

    if estado == "sessao_criada":
        if evento == "solicitar" and mesma_tentativa:
            return "reutilizar_sessao"

        return "bloquear"

    if estado == "expirada":
        if (
            evento == "recuperar"
            and not mesma_tentativa
            and recuperacao_autorizada
        ):
            return "substituir_reserva"

        return "bloquear"

    return "bloquear"
