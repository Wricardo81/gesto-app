
"""Entrega de OTP por template de autenticacao WhatsApp Meta.

Este modulo nao oferece transporte fake nem envia mensagens
automaticamente. O codigo OTP nunca deve ser registrado em logs.
"""

import re

import requests


def montar_payload_otp_meta(
    *,
    telefone_destino: str,
    codigo: str,
    template_name: str,
    language_code: str = "pt_BR",
) -> dict:
    """Monta o payload de um template de autenticacao aprovado."""

    if not isinstance(codigo, str) or not re.fullmatch(
        r"[0-9]{6}", codigo
    ):
        raise ValueError("Codigo OTP invalido.")

    if not isinstance(template_name, str) or not re.fullmatch(
        r"[a-z][a-z0-9_]{0,511}",
        template_name,
    ):
        raise ValueError("Nome do template invalido.")

    if not isinstance(language_code, str) or not re.fullmatch(
        r"[a-z]{2}(?:_[A-Z]{2})?",
        language_code,
    ):
        raise ValueError("Idioma do template invalido.")

    if not isinstance(telefone_destino, str):
        raise ValueError("Telefone invalido.")

    telefone = telefone_destino.strip()

    if not re.fullmatch(r"[1-9][0-9]{7,14}", telefone):
        raise ValueError("Telefone invalido.")

    return {
        "messaging_product": "whatsapp",
        "to": telefone,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {
                "code": language_code,
            },
            "components": [
                {
                    "type": "body",
                    "parameters": [
                        {
                            "type": "text",
                            "text": codigo,
                        },
                    ],
                },
                {
                    "type": "button",
                    "sub_type": "url",
                    "index": "0",
                    "parameters": [
                        {
                            "type": "text",
                            "text": codigo,
                        },
                    ],
                },
            ],
        },
    }


def enviar_otp_meta(
    *,
    access_token: str,
    phone_number_id: str,
    telefone_destino: str,
    codigo: str,
    template_name: str,
    language_code: str = "pt_BR",
    graph_api_version: str,
    base_url: str = "https://graph.facebook.com",
    timeout_seconds: int = 20,
) -> dict:
    """Solicita envio de template OTP pela API oficial da Meta.

    Retorna apenas metadados permitidos, sem codigo ou token.
    O retorno enviado=True indica aceite da API, nao entrega.
    """

    if not isinstance(access_token, str) or not access_token.strip():
        raise ValueError("Credencial Meta nao configurada.")

    if not isinstance(phone_number_id, str) or not re.fullmatch(
        r"[0-9]+", phone_number_id.strip()
    ):
        raise ValueError("Identificador Meta invalido.")

    if not isinstance(graph_api_version, str) or not re.fullmatch(
        r"v[0-9]+[.][0-9]+", graph_api_version.strip()
    ):
        raise ValueError("Versao Graph API invalida.")

    if not isinstance(base_url, str) or (
        base_url.rstrip("/") != "https://graph.facebook.com"
    ):
        raise ValueError("Base URL Meta invalida.")

    if (
        not isinstance(timeout_seconds, int)
        or isinstance(timeout_seconds, bool)
        or not 1 <= timeout_seconds <= 60
    ):
        raise ValueError("Timeout HTTP invalido.")

    payload = montar_payload_otp_meta(
        telefone_destino=telefone_destino,
        codigo=codigo,
        template_name=template_name,
        language_code=language_code,
    )

    url = (
        f"https://graph.facebook.com/"
        f"{graph_api_version.strip()}/"
        f"{phone_number_id.strip()}/messages"
    )

    try:
        resposta = requests.post(
            url,
            json=payload,
            headers={
                "Authorization": f"Bearer {access_token.strip()}",
                "Content-Type": "application/json",
            },
            timeout=timeout_seconds,
        )
    except requests.RequestException as exc:
        raise RuntimeError(
            "Falha de comunicacao com a API da Meta."
        ) from None

    if not 200 <= resposta.status_code < 300:
        raise RuntimeError(
            "API da Meta recusou a solicitacao de envio OTP."
        )

    try:
        dados = resposta.json()
    except ValueError:
        raise RuntimeError(
            "Resposta invalida da API da Meta."
        ) from None

    if not isinstance(dados, dict):
        raise RuntimeError("Resposta invalida da API da Meta.")

    mensagens = dados.get("messages")

    if (
        not isinstance(mensagens, list)
        or not mensagens
        or not isinstance(mensagens[0], dict)
    ):
        raise RuntimeError(
            "API da Meta nao confirmou aceite da mensagem."
        )

    mensagem_id = mensagens[0].get("id")

    if not isinstance(mensagem_id, str) or not mensagem_id.strip():
        raise RuntimeError(
            "API da Meta nao retornou identificador da mensagem."
        )

    return {
        "enviado": True,
        "provider": "meta",
        "provider_message_id": mensagem_id.strip(),
    }
