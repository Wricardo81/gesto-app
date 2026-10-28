"""Leitura isolada de uma reserva Stripe persistida.

Nao cria checkout, nao confirma pagamento e nao faz commit.
O snapshot retornado pode ser usado apos fechar a sessao.
"""

from sqlalchemy import select


CAMPOS_RESERVA = (
    "barbearia_id",
    "tentativa_id",
    "payload_fingerprint",
    "estado",
    "stripe_checkout_session_id",
    "expira_em",
)


def consultar_snapshot_reserva_checkout(
    *,
    abrir_sessao,
    db_comercial,
    tabela,
    barbearia_id,
):
    """
    Retorna (situacao, snapshot).

    situacao:
      reserva_encontrada
      reserva_ausente
      bloquear
      erro_persistencia
      erro_isolamento

    Nunca reutiliza ou fecha a sessao comercial.
    """
    bloqueado = ("bloquear", None)

    if (
        not isinstance(barbearia_id, int)
        or isinstance(barbearia_id, bool)
        or barbearia_id <= 0
        or db_comercial is None
        or not callable(abrir_sessao)
        or tabela is None
    ):
        return bloqueado

    try:
        colunas = tabela.c
        campos = [getattr(colunas, nome) for nome in CAMPOS_RESERVA]
    except (AttributeError, TypeError, KeyError):
        return bloqueado

    sessao = None
    resultado = ("erro_persistencia", None)
    rollback_ok = True
    close_ok = True

    try:
        sessao = abrir_sessao()

        if sessao is None or sessao is db_comercial:
            return ("erro_isolamento", None)

        consulta = (
            select(*campos)
            .where(colunas.barbearia_id == barbearia_id)
        )

        linha = sessao.execute(consulta).mappings().one_or_none()

        if linha is None:
            resultado = ("reserva_ausente", None)
        else:
            snapshot = {
                nome: linha[nome]
                for nome in CAMPOS_RESERVA
            }

            if snapshot["barbearia_id"] != barbearia_id:
                resultado = bloqueado
            else:
                resultado = ("reserva_encontrada", snapshot)

    except Exception:
        resultado = ("erro_persistencia", None)

    finally:
        if sessao is not None and sessao is not db_comercial:
            try:
                sessao.rollback()
            except Exception:
                rollback_ok = False

            try:
                sessao.close()
            except Exception:
                close_ok = False

    if not rollback_ok or not close_ok:
        return ("erro_persistencia", None)

    return resultado
