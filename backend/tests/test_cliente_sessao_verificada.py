"""
Contratos de seguranca das sessoes verificadas dos clientes.

Sem banco de dados ou rede.
"""

from datetime import datetime, timedelta, UTC
import re

import pytest

from services import cliente_verificacao_service as servico


def agora():
    return datetime.now(UTC).replace(tzinfo=None)


def test_token_possui_entropia_suficiente():
    token = servico.gerar_token_sessao_cliente()

    assert isinstance(token, str)
    assert len(token) >= 43
    assert re.fullmatch(r"[A-Za-z0-9_-]+", token)


def test_tokens_gerados_sao_diferentes():
    tokens = {
        servico.gerar_token_sessao_cliente()
        for _ in range(20)
    }

    assert len(tokens) == 20


def test_hash_nao_armazena_token_original():
    token = "token-ficticio-para-teste"

    resultado = servico.calcular_hash_sessao_cliente(
        token=token,
        tenant_slug="tenant-a",
        chave_secreta="segredo-exclusivo-de-teste",
    )

    assert resultado != token
    assert re.fullmatch(r"[0-9a-f]{64}", resultado)


def test_hash_isolado_por_tenant():
    token = "token-ficticio-para-teste"

    primeiro = servico.calcular_hash_sessao_cliente(
        token=token,
        tenant_slug="tenant-a",
        chave_secreta="segredo-exclusivo-de-teste",
    )

    segundo = servico.calcular_hash_sessao_cliente(
        token=token,
        tenant_slug="tenant-b",
        chave_secreta="segredo-exclusivo-de-teste",
    )

    assert primeiro != segundo


def test_sessao_valida_pode_ser_utilizada():
    momento = agora()

    assert servico.sessao_cliente_esta_valida(
        agora=momento,
        expira_em=momento + timedelta(minutes=30),
        revogado_em=None,
    ) is True


def test_sessao_expirada_e_rejeitada():
    momento = agora()

    assert servico.sessao_cliente_esta_valida(
        agora=momento,
        expira_em=momento - timedelta(seconds=1),
        revogado_em=None,
    ) is False


def test_sessao_revogada_e_rejeitada():
    momento = agora()

    assert servico.sessao_cliente_esta_valida(
        agora=momento,
        expira_em=momento + timedelta(minutes=30),
        revogado_em=momento,
    ) is False


@pytest.mark.parametrize(
    "token",
    ["", " ", None],
)
def test_hash_rejeita_token_invalido(token):
    with pytest.raises(ValueError):
        servico.calcular_hash_sessao_cliente(
            token=token,
            tenant_slug="tenant-a",
            chave_secreta="segredo-exclusivo-de-teste",
        )


def test_sessao_no_instante_de_expiracao_e_rejeitada():
    momento = agora()

    assert servico.sessao_cliente_esta_valida(
        agora=momento,
        expira_em=momento,
        revogado_em=None,
    ) is False
