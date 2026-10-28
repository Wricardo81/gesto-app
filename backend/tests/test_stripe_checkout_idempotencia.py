"""
Testes da chave deterministica de idempotencia.

Nao executam chamadas Stripe ou banco.
"""

import ast
from pathlib import Path

import pytest


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_idempotencia.py"
)

arvore = ast.parse(
    ARQUIVO.read_text(encoding="utf-8-sig")
)

ambiente = {}

exec(
    compile(arvore, str(ARQUIVO), "exec"),
    ambiente,
)

gerar = ambiente["gerar_chave_idempotencia_checkout"]


def test_mesma_empresa_e_tentativa_mesma_chave():
    primeira = gerar(barbearia_id=15, tentativa_id="tentativa_001")
    segunda = gerar(barbearia_id=15, tentativa_id="tentativa_001")

    assert primeira == segunda


def test_chave_muda_para_outra_empresa():
    primeira = gerar(barbearia_id=15, tentativa_id="t1")
    segunda = gerar(barbearia_id=16, tentativa_id="t1")

    assert primeira != segunda


def test_chave_muda_para_outra_tentativa():
    primeira = gerar(barbearia_id=15, tentativa_id="t1")
    segunda = gerar(barbearia_id=15, tentativa_id="t2")

    assert primeira != segunda


def test_chave_tem_prefixo_versionado():
    chave = gerar(barbearia_id=15, tentativa_id="t1")

    assert chave.startswith("bitsagenda-checkout-v1-")
    assert len(chave) < 255


def test_chave_nao_expoe_identificadores_originais():
    chave = gerar(
        barbearia_id=987654,
        tentativa_id="tentativa_sigilo_123",
    )

    assert "987654" not in chave
    assert "tentativa_sigilo_123" not in chave


@pytest.mark.parametrize(
    "empresa",
    [None, 0, -1, True, "15", 1.5],
)
def test_empresa_invalida(empresa):
    with pytest.raises(ValueError):
        gerar(
            barbearia_id=empresa,
            tentativa_id="t1",
        )


@pytest.mark.parametrize(
    "tentativa",
    [
        None,
        "",
        " ",
        " t1",
        "t1 ",
        "t 1",
        "t/1",
        "t:1",
        "x" * 65,
        True,
        123,
        "?bc",
    ],
)
def test_tentativa_invalida(tentativa):
    with pytest.raises(ValueError):
        gerar(
            barbearia_id=15,
            tentativa_id=tentativa,
        )


@pytest.mark.parametrize(
    "tentativa",
    [
        "t1",
        "tentativa_001",
        "tentativa-001",
        "ABC_123-xyz",
        "x" * 64,
    ],
)
def test_tentativa_valida(tentativa):
    chave = gerar(
        barbearia_id=15,
        tentativa_id=tentativa,
    )

    assert chave.startswith("bitsagenda-checkout-v1-")


def test_repeticao_nao_altera_argumentos():
    dados = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_001",
    }

    copia = dados.copy()

    assert gerar(**dados) == gerar(**dados)
    assert dados == copia


def test_funcao_nao_executa_operacoes_externas():
    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "gerar_chave_idempotencia_checkout"
    )

    texto = ast.unparse(funcao)

    for proibido in (
        "db.commit",
        "db.execute",
        "stripe.checkout",
        "Session.create",
        "Session.retrieve",
    ):
        assert proibido not in texto
