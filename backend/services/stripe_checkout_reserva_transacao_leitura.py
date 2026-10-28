"""
Encerramento explicito da leitura da reserva Stripe.

BITSAGENDA_STRIPE_RESERVA_LEITURA_FINALIZADA_V1

Utilizar somente com sessao SQLAlchemy dedicada e
sem alteracoes pendentes de outras operacoes.

A leitura utiliza FOR UPDATE; rollback encerra a
transacao e libera o bloqueio antes da etapa externa.

Esta funcao nao chama Stripe nem concede acesso.
"""

from sqlalchemy.exc import SQLAlchemyError


def consultar_reserva_checkout_sem_lock_pendente(
    *,
    db,
    modelo,
    barbearia_id,
    tentativa_id,
    payload_fingerprint,
    conferir_reserva,
    consultar_reserva,
):
    """
    Finaliza a transacao antes de devolver a decisao.

    O resultado nao constitui permissao para criar
    uma nova sessao Stripe.

    A sessao recebida deve ser exclusiva desta operacao.
    """
    if not callable(consultar_reserva):
        return "bloquear"

    if not callable(conferir_reserva):
        return "bloquear"

    if db is None:
        return "bloquear"

    try:
        decisao = consultar_reserva(
            db=db,
            modelo=modelo,
            barbearia_id=barbearia_id,
            tentativa_id=tentativa_id,
            payload_fingerprint=payload_fingerprint,
            conferir_reserva=conferir_reserva,
        )
    except Exception:
        try:
            db.rollback()
        except Exception:
            pass
        return "erro_persistencia"

    # Mesmo no caminho de sucesso, o FOR UPDATE precisa
    # ser liberado antes de qualquer trabalho externo.
    try:
        db.rollback()
    except Exception:
        return "erro_persistencia"

    permitidas = {
        "reserva_ausente",
        "reutilizacao_compativel",
        "recuperar_sessao",
        "aguardar_reconciliacao",
        "bloquear",
    }

    if decisao == "erro_persistencia":
        return "erro_persistencia"

    if decisao not in permitidas:
        return "bloquear"

    return decisao
