"""Testes do transporte de confirmacao sem rede externa."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
import requests

from services import envio_confirmacao_cliente_service as modulo


BASE_URL = "https://agenda.exemplo.com/confirmar-email"


@pytest.fixture
def configuracao_fake(monkeypatch):
    monkeypatch.setattr(
        modulo,
        "settings",
        SimpleNamespace(
            email_transport_mode="fake",
            email_http_timeout_seconds=5,
        ),
    )


def enviar(**alteracoes):
    dados = {
        "email_destino": "cliente@example.com",
        "nome_cliente": "Cliente Teste",
        "token": "token-secreto-de-teste",
        "base_url": BASE_URL,
    }
    dados.update(alteracoes)
    return modulo.enviar_email_confirmacao_cliente(**dados)


def test_modo_fake_nao_envia_email(monkeypatch, configuracao_fake):
    post = Mock(
        side_effect=AssertionError("Nao deveria acessar a rede")
    )
    monkeypatch.setattr(modulo.requests, "post", post)

    resultado = enviar()

    assert resultado == {
        "transport": "fake",
        "accepted": True,
    }
    post.assert_not_called()


def test_token_nao_aparece_no_retorno_fake(configuracao_fake):
    resultado = enviar()
    assert "token-secreto-de-teste" not in str(resultado)


def test_url_http_publica_rejeitada(configuracao_fake):
    with pytest.raises(ValueError):
        enviar(base_url="http://agenda.exemplo.com/confirmar")


def test_modo_desconhecido_rejeitado(monkeypatch):
    monkeypatch.setattr(
        modulo.settings,
        "email_transport_mode",
        "desconhecido",
        raising=False,
    )

    with pytest.raises(modulo.ErroTransporteEmail):
        enviar()


@pytest.fixture
def configuracao_resend(monkeypatch):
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
        lambda: ("chave-ficticia", "teste@example.com"),
    )


def test_resend_envia_mensagem_sem_expor_token_no_retorno(
    monkeypatch,
    configuracao_resend,
):
    resposta = Mock()
    resposta.ok = True
    resposta.json.return_value = {"id": "email-teste-123"}

    post = Mock(return_value=resposta)
    monkeypatch.setattr(modulo.requests, "post", post)

    resultado = enviar()

    assert resultado == {
        "transport": "resend",
        "accepted": True,
        "provider_message_id": "email-teste-123",
    }

    argumentos = post.call_args.kwargs
    assert argumentos["json"]["to"] == ["cliente@example.com"]
    assert "token-secreto-de-teste" in argumentos["json"]["html"]
    assert argumentos["timeout"] == 5


def test_provedor_recusa_mensagem(monkeypatch, configuracao_resend):
    resposta = Mock()
    resposta.ok = False

    monkeypatch.setattr(
        modulo.requests,
        "post",
        Mock(return_value=resposta),
    )

    with pytest.raises(modulo.ErroTransporteEmail):
        enviar()


def test_falha_de_conexao_e_controlada(
    monkeypatch,
    configuracao_resend,
):
    monkeypatch.setattr(
        modulo.requests,
        "post",
        Mock(side_effect=requests.ConnectionError("falha simulada")),
    )

    with pytest.raises(modulo.ErroTransporteEmail):
        enviar()


def test_resposta_sem_json_nao_impede_aceitacao(
    monkeypatch,
    configuracao_resend,
):
    resposta = Mock()
    resposta.ok = True
    resposta.json.side_effect = ValueError("JSON ausente")

    monkeypatch.setattr(
        modulo.requests,
        "post",
        Mock(return_value=resposta),
    )

    resultado = enviar()

    assert resultado["accepted"] is True
    assert resultado["provider_message_id"] is None
