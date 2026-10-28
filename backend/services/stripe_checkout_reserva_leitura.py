"""
Leitura transacional da reserva de checkout Stripe.

BITSAGENDA_STRIPE_RESERVA_LEITURA_V1

A funcao consulta uma reserva e aplica o contrato
de identidade existente.

O chamador administra a transacao. Este servico nao
faz commit, nao cria checkout e nao libera acesso.

O bloqueio FOR UPDATE deve ser liberado antes de
qualquer chamada externa ao Stripe.
"""

from sqlalchemy.exc import SQLAlchemyError


def consultar_reserva_checkout_persistida(
    *,
    db,
    modelo,
    barbearia_id,
    tentativa_id,
    payload_fingerprint,
    conferir_reserva,
):
    """
    Retorna uma decisao e nunca o objeto ORM.

    O resultado nao autoriza iniciar outra chamada Stripe.
    """
    if (
        not isinstance(barbearia_id, int)
        or isinstance(barbearia_id, bool)
        or barbearia_id <= 0
    ):
        return "bloquear"

    if not callable(conferir_reserva):
        return "bloquear"

    if getattr(modelo, "__tablename__", None) != (
        "stripe_checkout_reservas"
    ):
        return "bloquear"

    try:
        reserva = (
            db.query(modelo)
            .filter(modelo.barbearia_id == barbearia_id)
            .with_for_update()
            .first()
        )

        if reserva is None:
            return "reserva_ausente"

        return conferir_reserva(
            reserva=reserva,
            barbearia_id=barbearia_id,
            tentativa_id=tentativa_id,
            payload_fingerprint=payload_fingerprint,
        )

    except SQLAlchemyError:
        try:
            db.rollback()
        except SQLAlchemyError:
            pass
        return "erro_persistencia"
