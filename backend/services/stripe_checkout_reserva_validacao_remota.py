"""Valida recuperacao de uma sessao Stripe ja persistida.

Nao consulta Stripe, nao faz commit e nao autoriza nova criacao.
"""

from urllib.parse import urlsplit

from services.stripe_checkout_reserva_reconciliacao import (
    decidir_reconciliacao_checkout,
)


def validar_checkout_reservado_para_recuperacao(
    *,
    barbearia,
    reserva,
    sessao_remota,
):
    """Retorna (decisao, url) sem alterar objetos recebidos.

    Apenas 'recuperar_sessao_existente' pode conter uma URL.
    Todos os demais estados sao conservadores.
    """
    bloqueado = ("bloquear", None)

    if barbearia is None or reserva is None:
        return bloqueado

    empresa_id = getattr(barbearia, "id", None)
    reserva_empresa = getattr(reserva, "barbearia_id", None)
    tentativa = getattr(reserva, "tentativa_id", None)
    sessao_reserva = getattr(
        reserva, "stripe_checkout_session_id", None
    )
    estado_reserva = getattr(reserva, "estado", None)
    sessao_comercial = getattr(
        barbearia, "stripe_checkout_session_id", None
    )

    if (
        not isinstance(empresa_id, int)
        or isinstance(empresa_id, bool)
        or empresa_id <= 0
        or reserva_empresa != empresa_id
        or estado_reserva != "sessao_criada"
        or not isinstance(sessao_reserva, str)
        or not sessao_reserva.strip()
    ):
        return bloqueado

    # Um vinculo comercial diferente nunca pode ser substituido.
    if sessao_comercial is not None:
        if (
            not isinstance(sessao_comercial, str)
            or (
                sessao_comercial.strip()
                and sessao_comercial.strip() != sessao_reserva
            )
        ):
            return bloqueado

    decisao = decidir_reconciliacao_checkout(
        barbearia_id=empresa_id,
        tentativa_id=tentativa,
        sessao_remota=sessao_remota,
        sessao_id_esperada=sessao_reserva,
    )

    if decisao != "recuperar_sessao_existente":
        return decisao, None

    if not isinstance(sessao_remota, dict):
        return bloqueado

    url = sessao_remota.get("url")
    if not isinstance(url, str) or not url:
        return bloqueado

    try:
        partes = urlsplit(url)
        url_valida = (
            partes.scheme == "https"
            and bool(partes.hostname)
            and partes.username is None
            and partes.password is None
            and not partes.fragment
        )
    except ValueError:
        url_valida = False

    if not url_valida:
        return bloqueado

    return "recuperar_sessao_existente", url
