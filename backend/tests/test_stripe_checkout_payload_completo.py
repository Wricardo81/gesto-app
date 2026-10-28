"""
Testes do payload completo de Checkout Stripe.

Sem acesso a banco ou API Stripe.
"""

import ast
from copy import deepcopy
from pathlib import Path

import pytest


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_payload_completo.py"
)

arvore = ast.parse(
    ARQUIVO.read_text(encoding="utf-8-sig")
)

ambiente = {}
exec(compile(arvore, str(ARQUIVO), "exec"), ambiente)

preparar = ambiente["preparar_payload_checkout_tentativa"]
fingerprint = ambiente["gerar_fingerprint_payload_checkout"]


@pytest.fixture
def payload():
    return {
        "mode": "subscription",
        "line_items": [
            {"price": "price_abc123", "quantity": 1}
        ],
        "success_url": "https://exemplo.test/sucesso",
        "cancel_url": "https://exemplo.test/cancelar",
        "metadata": {
            "barbearia_id": "15",
            "tenant_slug": "barbearia-teste",
            "plano_codigo": "essencial",
            "periodicidade": "mensal",
        },
        "subscription_data": {
            "metadata": {
                "barbearia_id": "15",
                "tenant_slug": "barbearia-teste",
                "plano_codigo": "essencial",
                "periodicidade": "mensal",
            }
        },
        "customer": "cus_123",
    }


def test_identidade_inserida_nos_dois_metadados(payload):
    resultado = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    assert resultado["metadata"]["tentativa_id"] == "tentativa_001"
    assert (
        resultado["subscription_data"]["metadata"]["tentativa_id"]
        == "tentativa_001"
    )


def test_payload_original_nao_modificado(payload):
    original = deepcopy(payload)

    resultado = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    assert payload == original
    assert resultado is not payload
    assert resultado["metadata"] is not payload["metadata"]


def test_parametros_comerciais_preservados(payload):
    resultado = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    for chave in (
        "mode",
        "line_items",
        "success_url",
        "cancel_url",
        "customer",
    ):
        assert resultado[chave] == payload[chave]


def test_customer_email_tambem_preservado(payload):
    payload.pop("customer")
    payload["customer_email"] = "cliente@exemplo.test"

    resultado = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    assert resultado["customer_email"] == "cliente@exemplo.test"
    assert "customer" not in resultado


def test_repeticao_deterministica(payload):
    primeira = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    segunda = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    assert primeira == segunda
    assert fingerprint(parametros_checkout=primeira) == (
        fingerprint(parametros_checkout=segunda)
    )


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("price", "price_outro"),
        ("quantity", 2),
    ],
)
def test_alteracao_de_item_muda_hash(payload, campo, valor):
    original = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    modificado = deepcopy(original)
    modificado["line_items"][0][campo] = valor

    assert fingerprint(parametros_checkout=original) != (
        fingerprint(parametros_checkout=modificado)
    )


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("success_url", "https://exemplo.test/novo"),
        ("cancel_url", "https://exemplo.test/outro"),
        ("customer", "cus_outro"),
        ("mode", "payment"),
    ],
)
def test_alteracao_parametro_muda_hash(payload, campo, valor):
    original = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    modificado = deepcopy(original)
    modificado[campo] = valor

    assert fingerprint(parametros_checkout=original) != (
        fingerprint(parametros_checkout=modificado)
    )


def test_tentativa_diferente_muda_hash(payload):
    primeira = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    segunda = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_002",
    )

    assert fingerprint(parametros_checkout=primeira) != (
        fingerprint(parametros_checkout=segunda)
    )


def test_ordem_das_chaves_nao_altera_hash(payload):
    preparado = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    invertido = dict(reversed(list(preparado.items())))

    assert fingerprint(parametros_checkout=preparado) == (
        fingerprint(parametros_checkout=invertido)
    )


def test_metadata_assinatura_afeta_hash(payload):
    original = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    modificado = deepcopy(original)
    modificado["subscription_data"]["metadata"][
        "periodicidade"
    ] = "anual"

    assert fingerprint(parametros_checkout=original) != (
        fingerprint(parametros_checkout=modificado)
    )


@pytest.mark.parametrize(
    "invalido",
    [
        None,
        "",
        " ",
        "t 1",
        "t/1",
        "x" * 65,
        True,
    ],
)
def test_tentativa_invalida_bloqueada(payload, invalido):
    with pytest.raises(ValueError):
        preparar(
            parametros_checkout=payload,
            tentativa_id=invalido,
        )


def test_identidade_conflitante_bloqueada(payload):
    payload["metadata"]["tentativa_id"] = "outra_tentativa"

    with pytest.raises(ValueError):
        preparar(
            parametros_checkout=payload,
            tentativa_id="tentativa_001",
        )


def test_identidade_conflitante_na_assinatura(payload):
    payload["subscription_data"]["metadata"][
        "tentativa_id"
    ] = "outra_tentativa"

    with pytest.raises(ValueError):
        preparar(
            parametros_checkout=payload,
            tentativa_id="tentativa_001",
        )


@pytest.mark.parametrize(
    "campo",
    ["metadata", "subscription_data"],
)
def test_estrutura_invalida_bloqueada(payload, campo):
    payload[campo] = None

    with pytest.raises(ValueError):
        preparar(
            parametros_checkout=payload,
            tentativa_id="tentativa_001",
        )


def test_metadata_assinatura_ausente_bloqueada(payload):
    payload["subscription_data"].pop("metadata")

    with pytest.raises(ValueError):
        preparar(
            parametros_checkout=payload,
            tentativa_id="tentativa_001",
        )


def test_hash_rejeita_objetos_nao_serializaveis(payload):
    payload["objeto"] = object()

    with pytest.raises(ValueError):
        fingerprint(parametros_checkout=payload)


def test_hash_rejeita_nan(payload):
    payload["quantidade_invalida"] = float("nan")

    with pytest.raises(ValueError):
        fingerprint(parametros_checkout=payload)


def test_nenhuma_funcao_chama_stripe_ou_banco():
    proibidas = {
        "db.execute",
        "db.commit",
        "db.rollback",
        "stripe.checkout.Session.create",
        "stripe.checkout.Session.retrieve",
    }

    for funcao in arvore.body:
        if not isinstance(funcao, ast.FunctionDef):
            continue

        chamadas = {
            ast.unparse(no.func)
            for no in ast.walk(funcao)
            if isinstance(no, ast.Call)
        }

        assert chamadas.isdisjoint(proibidas)
