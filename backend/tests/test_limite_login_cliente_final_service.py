"""Testes deterministas da politica de login."""

from datetime import datetime, timedelta
import re

import pytest

from services.limite_login_cliente_final_service import (
    MAX_TENTATIVAS,
    avaliar_limite_login,
    gerar_chave_limite_conta,
)


AGORA = datetime(2026, 11, 3, 12, 0, 0)


def avaliar(tentativas, **alteracoes):
    dados = {
        "tentativas": tentativas,
        "janela_inicio": AGORA - timedelta(minutes=5),
        "bloqueado_ate": None,
        "agora": AGORA,
    }

    dados.update(alteracoes)
    return avaliar_limite_login(**dados)


def test_identificador_nao_expoe_email():
    chave = gerar_chave_limite_conta(
        email="CLIENTE@EXAMPLE.COM",
        chave_secreta="segredo-ficticio-de-testes",
    )

    assert re.fullmatch(r"[0-9a-f]{64}", chave)
    assert "cliente" not in chave


def test_email_normalizado_gera_mesma_chave():
    parametros = {
        "chave_secreta": "segredo-ficticio-de-testes"
    }

    primeira = gerar_chave_limite_conta(
        email=" CLIENTE@EXAMPLE.COM ",
        **parametros,
    )

    segunda = gerar_chave_limite_conta(
        email="cliente@example.com",
        **parametros,
    )

    assert primeira == segunda


def test_contas_diferentes_possuem_chaves_distintas():
    primeira = gerar_chave_limite_conta(
        email="a@example.com",
        chave_secreta="segredo-ficticio-de-testes",
    )

    segunda = gerar_chave_limite_conta(
        email="b@example.com",
        chave_secreta="segredo-ficticio-de-testes",
    )

    assert primeira != segunda


def test_quatro_tentativas_permitem_continuar():
    assert avaliar(4)["permitido"] is True


def test_cinco_tentativas_disparam_bloqueio():
    resultado = avaliar(MAX_TENTATIVAS)

    assert resultado["permitido"] is False
    assert resultado["bloqueado_ate"] == (
        AGORA + timedelta(minutes=15)
    )


def test_bloqueio_ativo_nao_e_liberado():
    bloqueado = AGORA + timedelta(minutes=10)

    resultado = avaliar(
        1,
        bloqueado_ate=bloqueado,
    )

    assert resultado["permitido"] is False
    assert resultado["bloqueado_ate"] == bloqueado


def test_janela_expirada_permita_reinicio():
    resultado = avaliar(
        5,
        janela_inicio=AGORA - timedelta(minutes=16),
    )

    assert resultado["permitido"] is True
    assert resultado["reiniciar_janela"] is True


def test_contador_negativo_rejeitado():
    with pytest.raises(ValueError):
        avaliar(-1)
