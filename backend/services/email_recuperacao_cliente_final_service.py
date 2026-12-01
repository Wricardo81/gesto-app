"""Transporte isolado de recuperacao de senha do cliente final."""

from html import escape
from urllib.parse import quote, urlsplit, urlunsplit

import requests

from settings import settings
from services.recuperacao_senha_email_service import (
    ErroTransporteEmail,
    RESEND_EMAILS_URL,
    normalizar_modo_email,
    validar_configuracao_resend,
)


def montar_link_recuperacao_cliente(*, base_url: str, token: str):
    if not isinstance(base_url, str):
        raise ValueError("URL invalida.")

    if not isinstance(token, str) or not token or len(token) > 256:
        raise ValueError("Token invalido.")

    partes = urlsplit(base_url.strip())

    if (
        partes.scheme not in ("http", "https")
        or not partes.hostname
        or partes.username is not None
        or partes.password is not None
        or partes.query
        or partes.fragment
        or "\\"
        in base_url
    ):
        raise ValueError("URL invalida.")

    if partes.scheme == "http" and partes.hostname not in (
        "localhost",
        "127.0.0.1",
    ):
        raise ValueError("HTTPS obrigatorio.")

    return urlunsplit(
        (
            partes.scheme,
            partes.netloc,
            partes.path,
            "",
            "token=" + quote(token, safe=""),
        )
    )


def montar_html_recuperacao_cliente(*, nome: str, url: str):
    nome_seguro = escape(str(nome or "Cliente").strip())
    url_segura = escape(url, quote=True)

    return (
        '<!doctype html><html lang="pt-BR">'
        '<head><meta charset="utf-8"></head><body>'
        f'<h2>Ol?, {nome_seguro}!</h2>'
        '<p>Recebemos uma solicita??o para redefinir sua '
        'senha do BitsAgenda OS.</p>'
        f'<p><a href="{url_segura}">Redefinir minha senha</a></p>'
        '<p>Este link expira em 30 minutos e s? pode ser '
        'utilizado uma vez.</p>'
        '<p>Se voc? n?o solicitou, ignore esta mensagem.</p>'
        '</body></html>'
    )


def enviar_email_recuperacao_cliente(
    *,
    email_destino: str,
    nome_cliente: str,
    token: str,
    base_url: str,
) -> dict:
    url = montar_link_recuperacao_cliente(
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
            "Modo de transporte de email invalido."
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
                    "Recupera??o de senha - BitsAgenda OS"
                ),
                "html": montar_html_recuperacao_cliente(
                    nome=nome_cliente,
                    url=url,
                ),
            },
            timeout=settings.email_http_timeout_seconds,
        )
    except requests.RequestException as erro:
        raise ErroTransporteEmail(
            "Falha de comunicacao com o provedor."
        ) from erro

    if not resposta.ok:
        raise ErroTransporteEmail(
            "Provedor recusou a mensagem."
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
