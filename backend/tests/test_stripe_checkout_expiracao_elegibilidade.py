"""
BITSAGENDA_CHECKOUT_EXPIRACAO_TESTES_V1

Executa a funcao real por AST sem carregar dependencias
externas e sem consultar Stripe ou banco de dados.
"""

import ast
from pathlib import Path

import pytest


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)

arvore = ast.parse(
    ROUTER.read_text(encoding="utf-8-sig")
)

funcoes = [
    no for no in arvore.body
    if isinstance(no, ast.FunctionDef)
    and no.name == "avaliar_expiracao_checkout_stripe"
]

assert len(funcoes) == 1

ambiente = {}

modulo = ast.fix_missing_locations(
    ast.Module(body=funcoes, type_ignores=[])
)

exec(compile(modulo, str(ROUTER), "exec"), ambiente)

avaliar = ambiente["avaliar_expiracao_checkout_stripe"]


@pytest.mark.parametrize(
    "decisao,status,expires_at,assinatura,agora,esperado",
    [
        (
            "verificar_expiracao", "expired",
            1000, None, 1200, "candidata_verificacao_final"
        ),
        (
            "verificar_expiracao", "expired",
            1200, None, 1200, "candidata_verificacao_final"
        ),
        (
            "verificar_expiracao", "expired",
            1300, None, 1200, "bloquear"
        ),
        (
            "verificar_expiracao", "expired",
            None, None, 1200, "bloquear"
        ),
        (
            "verificar_expiracao", "expired",
            0, None, 1200, "bloquear"
        ),
        (
            "verificar_expiracao", "expired",
            "1000", None, 1200, "bloquear"
        ),
        (
            "verificar_expiracao", "expired",
            True, None, 1200, "bloquear"
        ),
        (
            "verificar_expiracao", "expired",
            1000, None, None, "bloquear"
        ),
        (
            "verificar_expiracao", "expired",
            1000, None, 0, "bloquear"
        ),
        (
            "verificar_expiracao", "expired",
            1000, "sub_123", 1200, "reconciliar"
        ),
        (
            "reconciliar", "expired",
            1000, "sub_123", 1200, "bloquear"
        ),
        (
            "reutilizar", "open",
            1000, None, 1200, "bloquear"
        ),
        (
            "verificar_expiracao", "complete",
            1000, None, 1200, "bloquear"
        ),
        (
            "verificar_expiracao", "unknown",
            1000, None, 1200, "bloquear"
        ),
    ],
)
def test_elegibilidade_expiracao(
    decisao, status, expires_at, assinatura, agora, esperado
):
    resultado = avaliar(
        decisao=decisao,
        status_sessao=status,
        expires_at=expires_at,
        assinatura_id=assinatura,
        agora_unix=agora,
    )

    assert resultado == esperado
    assert resultado not in {
        "criar_checkout",
        "liberar_acesso",
        "confirmar_pagamento",
    }


def test_funcao_nao_tem_operacoes_externas():
    codigo = ast.unparse(funcoes[0])

    for termo in (
        "stripe.checkout",
        "db.commit",
        "Session.create",
        "Session.expire",
        "Session.retrieve",
    ):
        assert termo not in codigo
