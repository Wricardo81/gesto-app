"""
Contrato inicial da verificacao de clientes do BitsAgenda OS.

Testes independentes de banco, rede e transportes.
"""

import importlib.util
from pathlib import Path

import pytest


def carregar_servico():
    caminho = (
        Path(__file__).resolve().parents[1]
        / "services/cliente_verificacao_service.py"
    )

    assert caminho.is_file(), (
        "Modulo de verificacao ainda nao implementado."
    )

    especificacao = importlib.util.spec_from_file_location(
        "cliente_verificacao_service",
        caminho,
    )

    modulo = importlib.util.module_from_spec(
        especificacao
    )

    especificacao.loader.exec_module(modulo)

    return modulo


def test_otp_possui_seis_digitos():
    servico = carregar_servico()

    codigos = [
        servico.gerar_codigo_otp()
        for _ in range(30)
    ]

    assert all(
        isinstance(codigo, str)
        and len(codigo) == 6
        and codigo.isdecimal()
        for codigo in codigos
    )


def test_hash_otp_nao_armazena_codigo_puro():
    servico = carregar_servico()

    codigo = "123456"

    resultado = servico.calcular_hash_otp(
        codigo=codigo,
        tenant_slug="tenant-a",
        telefone="81999990001",
        desafio_id="desafio-001",
        chave_secreta="chave-ficticia-testes",
    )

    assert resultado != codigo
    assert isinstance(resultado, str)
    assert len(resultado) == 64


def test_hash_otp_isolado_por_tenant():
    servico = carregar_servico()

    parametros = {
        "codigo": "123456",
        "telefone": "81999990001",
        "desafio_id": "desafio-001",
        "chave_secreta": "chave-ficticia-testes",
    }

    hash_a = servico.calcular_hash_otp(
        tenant_slug="tenant-a",
        **parametros,
    )

    hash_b = servico.calcular_hash_otp(
        tenant_slug="tenant-b",
        **parametros,
    )

    assert hash_a != hash_b


def test_otp_rejeita_codigo_incorreto():
    servico = carregar_servico()

    parametros = {
        "tenant_slug": "tenant-a",
        "telefone": "81999990001",
        "desafio_id": "desafio-001",
        "chave_secreta": "chave-ficticia-testes",
    }

    hash_valido = servico.calcular_hash_otp(
        codigo="123456",
        **parametros,
    )

    assert servico.verificar_codigo_otp(
        codigo="123456",
        codigo_hash=hash_valido,
        **parametros,
    ) is True

    assert servico.verificar_codigo_otp(
        codigo="654321",
        codigo_hash=hash_valido,
        **parametros,
    ) is False
