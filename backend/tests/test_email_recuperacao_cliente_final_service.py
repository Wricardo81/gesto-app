"""Transporte de recuperacao sem rede externa."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from services import email_recuperacao_cliente_final_service as modulo


BASE = "https://agenda.exemplo.com/recuperar-senha.html"


@pytest.fixture
def fake(monkeypatch):
    monkeypatch.setattr(
        modulo,
        "settings",
        SimpleNamespace(
            email_transport_mode="fake",
            email_http_timeout_seconds=5,
        ),
    )


def enviar():
    return modulo.enviar_email_recuperacao_cliente(
        email_destino="cliente@example.com",
        nome_cliente="Cliente Teste",
        token="segredo-de-teste",
        base_url=BASE,
    )


def test_link_coloca_token_no_fragmento():
    url = modulo.montar_link_recuperacao_cliente(
        base_url=BASE,
        token="abc123",
    )

    assert url == BASE + "#token=abc123"


def test_url_http_publica_rejeitada():
    with pytest.raises(ValueError):
        modulo.montar_link_recuperacao_cliente(
            base_url="http://exemplo.com/recuperar",
            token="abc",
        )


def test_html_escapa_nome_e_url():
    html = modulo.montar_html_recuperacao_cliente(
        nome="<script>alert(1)</script>",
        url=BASE + '#token=abc"onclick="erro',
    )

    assert "<script>" not in html
    assert "&lt;script&gt;" in html
    assert 'onclick="erro' not in html


def test_fake_nao_acessa_rede(monkeypatch, fake):
    post = Mock(side_effect=AssertionError("Rede proibida"))
    monkeypatch.setattr(modulo.requests, "post", post)

    assert enviar() == {
        "transport": "fake",
        "accepted": True,
    }
    post.assert_not_called()


@pytest.fixture
def resend(monkeypatch):
    monkeypatch.setattr(
        modulo,
        "settings",
        SimpleNamespace(
            email_transport_mode="resend",
            email_http_timeout_seconds=5,
        ),
    )
    monkeypatch.setattr(
        modulo,
        "validar_configuracao_resend",
        lambda: ("chave-ficticia", "remetente@example.com"),
    )


def test_resend_simulado(monkeypatch, resend):
    resposta = Mock(ok=True)
    resposta.json.return_value = {"id": "simulado-123"}
    post = Mock(return_value=resposta)
    monkeypatch.setattr(modulo.requests, "post", post)

    resultado = enviar()

    assert resultado["accepted"] is True
    assert resultado["provider_message_id"] == "simulado-123"
    assert "segredo-de-teste" not in str(resultado)
    assert "#token=segredo-de-teste" in (
        post.call_args.kwargs["json"]["html"]
    )


def test_resend_recusa_envio(monkeypatch, resend):
    monkeypatch.setattr(
        modulo.requests,
        "post",
        Mock(return_value=Mock(ok=False)),
    )

    with pytest.raises(modulo.ErroTransporteEmail):
        enviar()


def test_falha_de_rede_controlada(monkeypatch, resend):
    monkeypatch.setattr(
        modulo.requests,
        "post",
        Mock(side_effect=requests.ConnectionError("simulado")),
    )

    with pytest.raises(modulo.ErroTransporteEmail):
        enviar()
