"""
Testes da identidade imutavel de checkout Stripe.

Nenhum acesso ao banco ou a API Stripe.
"""

import ast
from pathlib import Path

import pytest


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_payload_identidade.py"
)

arvore = ast.parse(
    ARQUIVO.read_text(encoding="utf-8-sig")
)

ambiente = {}

exec(
    compile(arvore, str(ARQUIVO), "exec"),
    ambiente,
)

gerar = ambiente["gerar_fingerprint_checkout"]
conferir = ambiente["conferir_fingerprint_checkout"]


@pytest.fixture
def dados():
    return {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_001",
        "plano_codigo": "essencial",
        "periodicidade": "mensal",
        "stripe_price_id": "price_abc123",
        "stripe_customer_id": "cus_abc123",
    }


def test_mesmos_parametros_geram_mesmo_hash(dados):
    assert gerar(**dados) == gerar(**dados)


def test_hash_sha256_sem_dados_em_claro(dados):
    fingerprint = gerar(**dados)

    assert len(fingerprint) == 64
    assert all(caractere in "0123456789abcdef" for caractere in fingerprint)
    assert "essencial" not in fingerprint
    assert "price_abc123" not in fingerprint


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("barbearia_id", 16),
        ("tentativa_id", "tentativa_002"),
        ("plano_codigo", "profissional"),
        ("periodicidade", "anual"),
        ("stripe_price_id", "price_xyz999"),
        ("stripe_customer_id", "cus_xyz999"),
        ("stripe_customer_id", None),
    ],
)
def test_alteracao_comercial_muda_fingerprint(
    dados, campo, valor
):
    original = gerar(**dados)
    dados[campo] = valor

    assert gerar(**dados) != original


def test_sem_customer_eh_valido_e_deterministico(dados):
    dados["stripe_customer_id"] = None

    assert gerar(**dados) == gerar(**dados)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("barbearia_id", None),
        ("barbearia_id", True),
        ("barbearia_id", 0),
        ("tentativa_id", " tentativa_001 "),
        ("tentativa_id", "t/1"),
        ("tentativa_id", "x" * 65),
        ("plano_codigo", ""),
        ("plano_codigo", "Plano Premium"),
        ("periodicidade", " mensal"),
        ("stripe_price_id", "produto_123"),
        ("stripe_price_id", ""),
        ("stripe_customer_id", "cliente_123"),
        ("stripe_customer_id", ""),
    ],
)
def test_parametros_invalidos_bloqueados(
    dados, campo, valor
):
    dados[campo] = valor

    with pytest.raises(ValueError):
        gerar(**dados)


def test_fingerprint_igual_e_aceito(dados):
    fingerprint = gerar(**dados)

    assert conferir(
        fingerprint_esperado=fingerprint,
        fingerprint_recebido=fingerprint,
    ) is True


def test_fingerprint_diferente_e_rejeitado(dados):
    fingerprint = gerar(**dados)

    assert conferir(
        fingerprint_esperado=fingerprint,
        fingerprint_recebido="0" * 64,
    ) is False


@pytest.mark.parametrize(
    "invalido",
    [
        None,
        "",
        "x",
        "Z" * 64,
        "0" * 63,
        123,
        True,
    ],
)
def test_fingerprint_invalido_rejeitado(dados, invalido):
    fingerprint = gerar(**dados)

    assert conferir(
        fingerprint_esperado=fingerprint,
        fingerprint_recebido=invalido,
    ) is False

    assert conferir(
        fingerprint_esperado=invalido,
        fingerprint_recebido=fingerprint,
    ) is False


def test_geracao_nao_modifica_parametros(dados):
    copia = dados.copy()

    gerar(**dados)

    assert dados == copia


def test_funcoes_nao_executam_operacoes_externas():
    for no in arvore.body:
        if not isinstance(no, ast.FunctionDef):
            continue

        texto = ast.unparse(no)

        for proibido in (
            "db.execute",
            "db.commit",
            "stripe.checkout",
            "Session.create",
            "Session.retrieve",
        ):
            assert proibido not in texto
