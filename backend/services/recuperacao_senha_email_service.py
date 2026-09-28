from html import escape
from urllib.parse import quote

import requests

from settings import settings


RESEND_EMAILS_URL = (
    "https://api.resend.com/emails"
)


class ErroTransporteEmail(
    RuntimeError
):
    pass


def normalizar_modo_email(
    valor: str | None,
) -> str:
    return str(
        valor or "fake"
    ).strip().lower()


def montar_url_redefinicao_senha(
    token: str,
) -> str:
    base = str(
        settings.frontend_base_url
        or ""
    ).strip().rstrip("/")

    if not base:
        raise ErroTransporteEmail(
            "FRONTEND_BASE_URL nao configurada."
        )

    token_codificado = quote(
        str(
            token
        ),
        safe="",
    )

    return (
        f"{base}/redefinir-senha.html"
        f"?token={token_codificado}"
    )


def montar_html_recuperacao_senha(
    url_redefinicao: str,
) -> str:
    url_segura = escape(
        url_redefinicao,
        quote=True,
    )

    return f"""
        <div
            style="
                font-family:Arial,sans-serif;
                max-width:560px;
                margin:0 auto;
                color:#0f172a;
            "
        >
            <h2>
                Redefinicao de senha
            </h2>

            <p>
                Recebemos uma solicitacao para
                redefinir a senha da sua conta.
            </p>

            <p>
                O link abaixo expira em 30 minutos
                e pode ser utilizado apenas uma vez.
            </p>

            <p style="margin:28px 0;">
                <a
                    href="{url_segura}"
                    style="
                        display:inline-block;
                        padding:12px 18px;
                        border-radius:10px;
                        background:#0A192F;
                        color:#64FFDA;
                        text-decoration:none;
                        font-weight:700;
                    "
                >
                    Definir nova senha
                </a>
            </p>

            <p>
                Se voce nao solicitou essa alteracao,
                ignore esta mensagem.
            </p>
        </div>
    """.strip()


def validar_configuracao_resend() -> tuple[
    str,
    str,
]:
    api_key = str(
        settings.resend_api_key
        or ""
    ).strip()

    remetente = str(
        settings.password_reset_email_from
        or ""
    ).strip()

    if not api_key:
        raise ErroTransporteEmail(
            "RESEND_API_KEY nao configurada."
        )

    if not remetente:
        raise ErroTransporteEmail(
            "PASSWORD_RESET_EMAIL_FROM "
            "nao configurado."
        )

    return (
        api_key,
        remetente,
    )


def enviar_email_recuperacao_senha(
    email_destino: str,
    token: str,
) -> dict:
    modo = normalizar_modo_email(
        settings.email_transport_mode
    )

    if modo == "fake":
        # Importante:
        # nao imprimir, nao registrar e nao retornar
        # o token puro.
        return {
            "transport":
                "fake",

            "accepted":
                True,
        }

    if modo != "resend":
        raise ErroTransporteEmail(
            "EMAIL_TRANSPORT_MODE invalido."
        )

    api_key, remetente = (
        validar_configuracao_resend()
    )

    url_redefinicao = (
        montar_url_redefinicao_senha(
            token
        )
    )

    resposta = requests.post(
        RESEND_EMAILS_URL,
        headers={
            "Authorization":
                f"Bearer {api_key}",

            "Content-Type":
                "application/json",
        },
        json={
            "from":
                remetente,

            "to":
                [
                    email_destino,
                ],

            "subject":
                "Redefina sua senha - BitsAgenda",

            "html":
                montar_html_recuperacao_senha(
                    url_redefinicao
                ),
        },
        timeout=(
            settings
            .email_http_timeout_seconds
        ),
    )

    if not resposta.ok:
        raise ErroTransporteEmail(
            "Provedor de email recusou "
            "a mensagem."
        )

    dados = {}

    try:
        dados = resposta.json() or {}
    except ValueError:
        dados = {}

    return {
        "transport":
            "resend",

        "accepted":
            True,

        "provider_message_id":
            dados.get(
                "id"
            ),
    }
