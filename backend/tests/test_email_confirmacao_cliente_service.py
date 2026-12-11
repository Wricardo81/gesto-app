"""Testes da montagem segura do e-mail de confirmacao."""

import pytest
from urllib.parse import urlsplit, parse_qs

from services.email_confirmacao_cliente_service import (
    montar_url_confirmacao_cliente,
    montar_html_confirmacao_cliente,
)


def test_url_https_aceita():
    url = montar_url_confirmacao_cliente(
        base_url="https://agenda.exemplo.com/confirmar-email",
        token="abc123",
    )

    partes = urlsplit(url)

    assert partes.scheme == "https"
    assert partes.path == "/confirmar-email"
    assert parse_qs(partes.query)["token"] == ["abc123"]


def test_url_local_http_aceita():
    url = montar_url_confirmacao_cliente(
        base_url="http://127.0.0.1:5500/confirmar-email.html",
        token="abc123",
    )

    assert url.startswith("http://127.0.0.1:5500/")


@pytest.mark.parametrize(
    "base_url",
    [
        "http://agenda.exemplo.com/confirmar",
        "javascript:alert(1)",
        "https://usuario:senha@agenda.exemplo.com/confirmar",
        "https://agenda.exemplo.com/confirmar?outro=valor",
        "https://agenda.exemplo.com/confirmar#fragmento",
        "/confirmar-email",
        "",
    ],
)
def test_url_insegura_ou_invalida_rejeitada(base_url):
    with pytest.raises(ValueError):
        montar_url_confirmacao_cliente(
            base_url=base_url,
            token="abc123",
        )


def test_token_especial_e_codificado():
    url = montar_url_confirmacao_cliente(
        base_url="https://agenda.exemplo.com/confirmar",
        token="abc+123/xyz=",
    )

    assert parse_qs(urlsplit(url).query)["token"] == [
        "abc+123/xyz="
    ]


def test_token_vazio_e_rejeitado():
    with pytest.raises(ValueError):
        montar_url_confirmacao_cliente(
            base_url="https://agenda.exemplo.com/confirmar",
            token="",
        )


def test_nome_html_e_escapado():
    html = montar_html_confirmacao_cliente(
        nome_cliente="<script>alert(1)</script>",
        url_confirmacao="https://agenda.exemplo.com/confirmar?token=abc",
    )

    assert "<script>" not in html
    assert "&lt;script&gt;" in html


def test_url_html_escapa_caracteres():
    html = montar_html_confirmacao_cliente(
        nome_cliente="Cliente Teste",
        url_confirmacao=(
            "https://agenda.exemplo.com/confirmar"
            '?token=abc" onclick="alert(1)'
        ),
    )

    assert 'onclick="alert(1)' not in html
    assert "&quot;" in html


def test_conteudo_informa_validade():
    html = montar_html_confirmacao_cliente(
        nome_cliente="Cliente Teste",
        url_confirmacao="https://agenda.exemplo.com/confirmar?token=abc",
    )

    assert "Cliente Teste" in html
    assert "30 minutos" in html
    assert "BitsAgenda OS" in html
