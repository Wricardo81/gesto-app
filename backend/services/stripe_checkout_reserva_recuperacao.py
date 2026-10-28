"""
Decisao conservadora para recuperar reservas Stripe.

BITSAGENDA_STRIPE_RESERVA_RECUPERACAO_V1

Esta funcao nao executa consultas externas, nao altera
reservas e nunca autoriza Session.create.

A decisao deve ser tomada depois de encerrar o bloqueio
transacional da leitura, com dados de uma reserva
validada para a empresa e a tentativa.
"""

from datetime import datetime, timezone


def decidir_recuperacao_reserva_checkout(
    *,
    decisao_leitura,
    estado_reserva,
    expira_em,
    agora_utc,
):
    """
    Devolve uma acao segura para a camada coordenadora.

    aguardar_operacao:
        A tentativa pode estar em andamento.

    reconciliar_reserva:
        Resultado remoto desconhecido; nao recriar.

    recuperar_sessao:
        Consultar sessao conhecida antes de reutilizar.

    verificar_sessao_remota:
        Sessao conhecida, mas prazo local vencido.

    bloquear:
        Identidade, estado ou dados inconsistentes.
    """
    if decisao_leitura not in (
        "reutilizacao_compativel",
        "recuperar_sessao",
    ):
        return "bloquear"

    if not isinstance(agora_utc, datetime):
        return "bloquear"

    if not isinstance(expira_em, datetime):
        return "bloquear"

    if agora_utc.tzinfo is None:
        return "bloquear"

    if expira_em.tzinfo is None:
        return "bloquear"

    if agora_utc.utcoffset() is None:
        return "bloquear"

    if expira_em.utcoffset() is None:
        return "bloquear"

    agora = agora_utc.astimezone(timezone.utc)
    expiracao = expira_em.astimezone(timezone.utc)

    vigente = agora < expiracao

    if (
        decisao_leitura == "reutilizacao_compativel"
        and estado_reserva == "reservado"
    ):
        if vigente:
            return "aguardar_operacao"

        return "reconciliar_reserva"

    if (
        decisao_leitura == "recuperar_sessao"
        and estado_reserva == "sessao_criada"
    ):
        if vigente:
            return "recuperar_sessao"

        return "verificar_sessao_remota"

    return "bloquear"
