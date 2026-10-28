"""
Testes da conferencia de reserva persistida.

Nao consultam banco nem Stripe.
"""

import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_conferencia.py"
)

arvore = ast.parse(
    ARQUIVO.read_text(encoding="utf-8-sig")
)

ambiente = {}
exec(compile(arvore, str(ARQUIVO), "exec"), ambiente)

conferir = ambiente["conferir_reserva_checkout_existente"]

FINGERPRINT = "a" * 64


def reserva(**alteracoes):
    dados = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_001",
        "payload_fingerprint": FINGERPRINT,
        "estado": "reservado",
        "stripe_checkout_session_id": None,
    }
    dados.update(alteracoes)
    return SimpleNamespace(**dados)


def parametros():
    return {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_001",
        "payload_fingerprint": FINGERPRINT,
    }


def test_mesma_tentativa_e_fingerprint_compativeis():
    assert conferir(
        reserva=reserva(),
        **parametros(),
    ) == "reutilizacao_compativel"


def test_sessao_existente_exige_recuperacao():
    assert conferir(
        reserva=reserva(
            estado="sessao_criada",
            stripe_checkout_session_id="cs_123",
        ),
        **parametros(),
    ) == "recuperar_sessao"


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("barbearia_id", 16),
        ("barbearia_id", None),
        ("barbearia_id", True),
        ("tentativa_id", "tentativa_002"),
        ("tentativa_id", None),
        ("payload_fingerprint", "b" * 64),
        ("payload_fingerprint", None),
        ("payload_fingerprint", "A" * 64),
    ],
)
def test_identidade_persistida_divergente_bloqueada(
    campo, valor
):
    assert conferir(
        reserva=reserva(**{campo: valor}),
        **parametros(),
    ) == "bloquear"


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("barbearia_id", 16),
        ("barbearia_id", 0),
        ("barbearia_id", True),
        ("tentativa_id", "outra_tentativa"),
        ("tentativa_id", ""),
        ("tentativa_id", " t1 "),
        ("payload_fingerprint", "b" * 64),
        ("payload_fingerprint", "A" * 64),
        ("payload_fingerprint", None),
    ],
)
def test_identidade_recebida_divergente_bloqueada(
    campo, valor
):
    dados = parametros()
    dados[campo] = valor

    assert conferir(
        reserva=reserva(),
        **dados,
    ) == "bloquear"


@pytest.mark.parametrize(
    "estado,sessao,esperado",
    [
        ("reservado", None, "reutilizacao_compativel"),
        ("reservado", "cs_123", "bloquear"),
        ("sessao_criada", "cs_123", "recuperar_sessao"),
        ("sessao_criada", None, "aguardar_reconciliacao"),
        ("sessao_criada", "invalida", "aguardar_reconciliacao"),
        ("concluida", "cs_123", "aguardar_reconciliacao"),
        ("expirada", None, "bloquear"),
        ("desconhecido", None, "bloquear"),
    ],
)
def test_estados_da_reserva(estado, sessao, esperado):
    assert conferir(
        reserva=reserva(
            estado=estado,
            stripe_checkout_session_id=sessao,
        ),
        **parametros(),
    ) == esperado


def test_reserva_ausente_bloqueada():
    assert conferir(
        reserva=None,
        **parametros(),
    ) == "bloquear"


def test_conferencia_nao_modifica_reserva():
    registro = reserva()
    anterior = vars(registro).copy()

    assert conferir(
        reserva=registro,
        **parametros(),
    ) == "reutilizacao_compativel"

    assert vars(registro) == anterior


def test_conferencia_nao_executa_operacoes_externas():
    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "conferir_reserva_checkout_existente"
    )

    # Verifica chamadas reais, nao o texto da docstring.
    chamadas = {
        ast.unparse(no.func)
        for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
    }

    proibidas = {
        "db.execute",
        "db.commit",
        "stripe.checkout.Session.create",
        "stripe.checkout.Session.retrieve",
        "stripe.checkout.Session.expire",
    }

    assert chamadas.isdisjoint(proibidas)
