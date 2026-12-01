"""Montagem de mensagens de confirmacao de e-mail."""

from html import escape
from urllib.parse import urlencode, urlsplit, urlunsplit


def montar_url_confirmacao_cliente(
    *,
    base_url: str,
    token: str,
) -> str:
    if not isinstance(base_url, str):
        raise ValueError("URL de confirmacao invalida.")

    if not isinstance(token, str) or not token:
        raise ValueError("Token de confirmacao invalido.")

    base_url = base_url.strip()

    partes = urlsplit(base_url)

    if (
        partes.scheme not in ("http", "https")
        or not partes.netloc
        or partes.username is not None
        or partes.password is not None
        or partes.query
        or partes.fragment
    ):
        raise ValueError("URL de confirmacao invalida.")

    # HTTP permitido somente para desenvolvimento local.
    if partes.scheme == "http" and partes.hostname not in (
        "localhost",
        "127.0.0.1",
    ):
        raise ValueError(
            "Confirmacao publica exige HTTPS."
        )

    consulta = urlencode({"token": token})

    return urlunsplit(
        (
            partes.scheme,
            partes.netloc,
            partes.path,
            consulta,
            "",
        )
    )


def montar_html_confirmacao_cliente(
    *,
    nome_cliente: str,
    url_confirmacao: str,
) -> str:
    nome_seguro = escape(
        str(nome_cliente or "Cliente").strip()
    )

    url_segura = escape(
        url_confirmacao,
        quote=True,
    )

    return f"""
    <!doctype html>
    <html lang="pt-BR">
    <head>
      <meta charset="utf-8">
      <title>Confirme seu e-mail - BitsAgenda OS</title>
    </head>
    <body>
      <h2>Ol?, {nome_seguro}!</h2>
      <p>
        Confirme seu e-mail para ativar sua conta
        no BitsAgenda OS.
      </p>
      <p>
        <a href="{url_segura}">
          Confirmar meu e-mail
        </a>
      </p>
      <p>Este link ? v?lido por 30 minutos.</p>
      <p>
        Se voc? n?o solicitou este cadastro,
        ignore esta mensagem.
      </p>
    </body>
    </html>
    """
