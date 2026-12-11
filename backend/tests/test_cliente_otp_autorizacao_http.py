"""Testes isolados da autorizacao HTTP OTP."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from services import cliente_otp_autorizacao_http as autorizacao


@pytest.fixture
def ambiente(monkeypatch):
    chamadas = []

    monkeypatch.setattr(
        autorizacao,
        "get_settings",
        lambda: SimpleNamespace(
            cliente_otp_secret_key="segredo-exclusivo-de-teste",
        ),
    )

    def validar(**kwargs):
        chamadas.append(kwargs)
        return True

    monkeypatch.setattr(
        autorizacao,
        "validar_sessao_verificada_cliente",
        validar,
    )

    return chamadas


def executar(
    *,
    token="Bearer token-valido",
    tenant="tenant-a",
    telefone="5581999999999",
):
    return autorizacao.exigir_sessao_otp_cliente(
        db=object(),
        tenant_slug=tenant,
        telefone=telefone,
        autorizacao=token,
    )


@pytest.mark.parametrize(
    "credencial",
    [
        None,
        "",
        "Basic token-valido",
        "Bearer",
        "Bearer token outro",
    ],
)
def test_rejeita_autorizacao_ausente_ou_malformada(
    ambiente,
    credencial,
):
    with pytest.raises(HTTPException) as erro:
        executar(token=credencial)

    assert erro.value.status_code == 401
    assert ambiente == []


def test_rejeita_token_invalido(ambiente, monkeypatch):
    monkeypatch.setattr(
        autorizacao,
        "validar_sessao_verificada_cliente",
        lambda **kwargs: False,
    )

    with pytest.raises(HTTPException) as erro:
        executar(token="Bearer token-invalido")

    assert erro.value.status_code == 401


@pytest.mark.parametrize(
    "motivo",
    [
        "expirado",
        "revogado",
        "outro-tenant",
        "outro-telefone",
    ],
)
def test_rejeita_sessao_invalida(
    ambiente,
    monkeypatch,
    motivo,
):
    def validar(**kwargs):
        # Representa uma recusa do validador persistido.
        return False

    monkeypatch.setattr(
        autorizacao,
        "validar_sessao_verificada_cliente",
        validar,
    )

    with pytest.raises(HTTPException) as erro:
        executar()

    assert erro.value.status_code == 401


def test_rejeita_autenticacao_sem_chave(
    ambiente,
    monkeypatch,
):
    monkeypatch.setattr(
        autorizacao,
        "get_settings",
        lambda: SimpleNamespace(
            cliente_otp_secret_key="",
        ),
    )

    with pytest.raises(HTTPException) as erro:
        executar()

    assert erro.value.status_code == 503


def test_aceita_sessao_valida_e_repassa_escopo(ambiente):
    executar()

    assert len(ambiente) == 1

    chamada = ambiente[0]

    assert chamada["tenant_slug"] == "tenant-a"
    assert chamada["telefone"] == "5581999999999"
    assert chamada["token"] == "token-valido"
    assert (
        chamada["chave_secreta"]
        == "segredo-exclusivo-de-teste"
    )

    assert chamada["agora"] is not None
