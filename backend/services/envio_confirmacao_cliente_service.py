"""Transporte de confirmacao de e-mail do cliente final."""

import requests

from settings import settings
from services.recuperacao_senha_email_service import (
    ErroTransporteEmail,
    RESEND_EMAILS_URL,
    normalizar_modo_email,
    validar_configuracao_resend,
)
from services.email_confirmacao_cliente_service import (
    montar_url_confirmacao_cliente,
    montar_html_confirmacao_cliente,
)


def enviar_email_confirmacao_cliente(
    *,
    email_destino: str,
    nome_cliente: str,
    token: str,
    base_url: str,
) -> dict:
    """Envia confirmacao sem expor token no retorno."""

    # Validar a URL mesmo em modo fake.
    url = montar_url_confirmacao_cliente(
        base_url=base_url,
        token=token,
    )

    modo = normalizar_modo_email(
        settings.email_transport_mode
    )

    if modo == "fake":
        return {
            "transport": "fake",
            "accepted": True,
        }

    if modo != "resend":
        raise ErroTransporteEmail(
            "EMAIL_TRANSPORT_MODE invalido."
        )

    chave, remetente = validar_configuracao_resend()

    try:
        resposta = requests.post(
            RESEND_EMAILS_URL,
            headers={
                "Authorization": f"Bearer {chave}",
                "Content-Type": "application/json",
            },
            json={
                "from": remetente,
                "to": [email_destino],
                "subject": (
                    "Confirme seu e-mail - BitsAgenda OS"
                ),
                "html": montar_html_confirmacao_cliente(
                    nome_cliente=nome_cliente,
                    url_confirmacao=url,
                ),
            },
            timeout=settings.email_http_timeout_seconds,
        )
    except requests.RequestException as exc:
        raise ErroTransporteEmail(
            "Falha de comunicacao com o provedor de email."
        ) from exc

    if not resposta.ok:
        raise ErroTransporteEmail(
            "Provedor de email recusou a mensagem."
        )

    try:
        dados = resposta.json() or {}
    except ValueError:
        dados = {}

    return {
        "transport": "resend",
        "accepted": True,
        "provider_message_id": dados.get("id"),
    }
