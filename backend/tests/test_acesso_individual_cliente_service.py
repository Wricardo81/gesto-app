"""Testes comportamentais de credenciais individuais."""

import pytest

from services.acesso_individual_cliente_service import (
    gerar_credencial_acesso_individual,
    validar_credencial_acesso_individual,
)


CHAVE = "chave-de-teste-com-mais-de-trinta-e-dois-caracteres"
OUTRA_CHAVE = "outra-chave-de-teste-com-mais-de-trinta-e-dois-caracteres"

TENANT = "empresa-a"
CODIGO = "agendamento-123"


def gerar(**opcoes):
    parametros = {
        "tenant_slug": TENANT,
        "codigo_publico": CODIGO,
        "chave_secreta": CHAVE,
        "agora": 1000,
    }
    parametros.update(opcoes)
    return gerar_credencial_acesso_individual(**parametros)


def validar(token, **opcoes):
    parametros = {
        "credencial": token,
        "tenant_slug": TENANT,
        "codigo_publico": CODIGO,
        "chave_secreta": CHAVE,
        "agora": 1001,
    }
    parametros.update(opcoes)
    return validar_credencial_acesso_individual(**parametros)


def test_token_valido_autoriza_agendamento_correto():
    assert validar(gerar()) is True


def test_token_adulterado_e_rejeitado():
    token = gerar()
    corpo, assinatura = token.split(".")
    adulterado = corpo + "." + ("A" * len(assinatura))
    assert validar(adulterado) is False


def test_token_de_outro_tenant_e_rejeitado():
    assert validar(
        gerar(),
        tenant_slug="empresa-b",
    ) is False


def test_token_de_outro_agendamento_e_rejeitado():
    assert validar(
        gerar(),
        codigo_publico="agendamento-456",
    ) is False


def test_token_expirado_e_rejeitado():
    assert validar(
        gerar(validade_segundos=60),
        agora=1060,
    ) is False


def test_token_emitido_no_futuro_e_rejeitado():
    assert validar(
        gerar(agora=2000),
        agora=1000,
    ) is False


def test_token_com_chave_errada_e_rejeitado():
    assert validar(
        gerar(),
        chave_secreta=OUTRA_CHAVE,
    ) is False


def test_codigo_publico_nao_funciona_como_token():
    assert validar(CODIGO) is False


def test_validade_acima_do_limite_e_rejeitada():
    with pytest.raises(ValueError):
        gerar(validade_segundos=3601)


def test_tokens_consecutivos_sao_diferentes():
    assert gerar() != gerar()


def test_token_malformado_e_rejeitado():
    assert validar("token-invalido") is False


def test_chave_curta_nao_pode_assinar():
    with pytest.raises(ValueError):
        gerar(chave_secreta="curta")
