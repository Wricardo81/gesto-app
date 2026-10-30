"""
Contratos de seguranca dos desafios OTP.

Testes de regras de validade, uso unico e tentativas.
Nenhum banco ou servico externo necessario.
"""

from datetime import datetime, timedelta, UTC

import pytest

from services import cliente_verificacao_service as servico


def agora():
    return datetime.now(UTC).replace(tzinfo=None)


def desafio(
    *,
    expira_em=None,
    tentativas=0,
    usado_em=None,
    bloqueado_em=None,
):
    momento = agora()

    return {
        "expira_em": (
            expira_em
            if expira_em is not None
            else momento + timedelta(minutes=5)
        ),
        "tentativas": tentativas,
        "usado_em": usado_em,
        "bloqueado_em": bloqueado_em,
    }


def test_desafio_valido_aceita_verificacao():
    momento = agora()

    dados = desafio(
        expira_em=momento + timedelta(minutes=5)
    )

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is True


def test_desafio_expirado_e_rejeitado():
    momento = agora()

    dados = desafio(
        expira_em=momento - timedelta(seconds=1)
    )

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is False


def test_desafio_no_instante_de_expiracao_e_rejeitado():
    momento = agora()

    dados = desafio(
        expira_em=momento
    )

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is False


def test_desafio_utilizado_nao_pode_ser_reutilizado():
    momento = agora()

    dados = desafio(
        usado_em=momento - timedelta(seconds=10)
    )

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is False


def test_desafio_bloqueado_e_rejeitado():
    momento = agora()

    dados = desafio(
        bloqueado_em=momento - timedelta(seconds=5)
    )

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is False


def test_cinco_tentativas_bloqueiam_desafio():
    momento = agora()

    dados = desafio(tentativas=5)

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is False


def test_quatro_tentativas_ainda_permitem_verificacao():
    momento = agora()

    dados = desafio(tentativas=4)

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is True


def test_tentativas_negativas_sao_rejeitadas():
    momento = agora()

    dados = desafio(tentativas=-1)

    assert servico.desafio_otp_pode_ser_verificado(
        agora=momento,
        **dados,
    ) is False
