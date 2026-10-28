"""
BITSAGENDA_CHECKOUT_EXPIRACAO_VINCULO_TESTES_V1

Testa a funcao real por AST, sem Stripe e sem banco.
"""

import ast
from pathlib import Path
from types import SimpleNamespace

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
    and no.name == "verificar_vinculo_local_checkout_expirado"
]

assert len(funcoes) == 1

ambiente = {}

exec(
    compile(
        ast.fix_missing_locations(
            ast.Module(body=funcoes, type_ignores=[])
        ),
        str(ROUTER),
        "exec",
    ),
    ambiente,
)

verificar = ambiente["verificar_vinculo_local_checkout_expirado"]


def criar_empresa(**alteracoes):
    dados = {
        "stripe_checkout_session_id": "cs_atual",
        "stripe_subscription_id": None,
        "plano_ativo": False,
        "status_assinatura": "checkout_criado",
        "status_pagamento": "pendente",
        "plano_codigo": "essencial",
    }

    dados.update(alteracoes)
    return SimpleNamespace(**dados)


def criar_consulta(**alteracoes):
    dados = {
        "sessao_id": "cs_atual",
        "status": "expired",
        "decisao": "verificar_expiracao",
        "elegibilidade_expiracao": "candidata_verificacao_final",
        "subscription_id": None,
    }

    dados.update(alteracoes)
    return dados


def test_sessao_expirada_valida_aprova_verificacao_local():
    empresa = criar_empresa()
    consulta = criar_consulta()

    assert verificar(
        barbearia=empresa, consulta=consulta
    ) == "verificacao_local_aprovada"


@pytest.mark.parametrize(
    "alteracoes,esperado",
    [
        (
            {"stripe_subscription_id": "sub_123"},
            "reconciliar",
        ),
        (
            {"plano_ativo": True},
            "bloquear",
        ),
        (
            {"plano_ativo": None},
            "bloquear",
        ),
        (
            {"stripe_checkout_session_id": "cs_antiga"},
            "bloquear",
        ),
        (
            {"stripe_checkout_session_id": None},
            "bloquear",
        ),
        (
            {"status_assinatura": "active"},
            "bloquear",
        ),
        (
            {"status_assinatura": "trial"},
            "bloquear",
        ),
        (
            {"status_assinatura": "desativada"},
            "bloquear",
        ),
    ],
)
def test_estados_locais_protegidos(alteracoes, esperado):
    empresa = criar_empresa(**alteracoes)

    assert verificar(
        barbearia=empresa,
        consulta=criar_consulta(),
    ) == esperado


@pytest.mark.parametrize(
    "alteracoes,esperado",
    [
        (
            {"sessao_id": "cs_antiga"},
            "bloquear",
        ),
        (
            {"sessao_id": None},
            "bloquear",
        ),
        (
            {"status": "open"},
            "bloquear",
        ),
        (
            {"status": "complete"},
            "bloquear",
        ),
        (
            {"decisao": "reconciliar"},
            "bloquear",
        ),
        (
            {"elegibilidade_expiracao": "bloquear"},
            "bloquear",
        ),
        (
            {"subscription_id": "sub_123"},
            "reconciliar",
        ),
    ],
)
def test_consulta_invalida_ou_inconclusiva(alteracoes, esperado):
    assert verificar(
        barbearia=criar_empresa(),
        consulta=criar_consulta(**alteracoes),
    ) == esperado


def test_consulta_ausente_bloqueada():
    assert verificar(
        barbearia=criar_empresa(),
        consulta=None,
    ) == "bloquear"


def test_verificacao_nao_modifica_empresa():
    empresa = criar_empresa()
    anterior = vars(empresa).copy()

    resultado = verificar(
        barbearia=empresa,
        consulta=criar_consulta(),
    )

    assert resultado == "verificacao_local_aprovada"
    assert vars(empresa) == anterior


def test_funcao_nao_executa_operacoes_externas():
    codigo = ast.unparse(funcoes[0])

    for termo in (
        "db.commit",
        "stripe.checkout",
        "Session.create",
        "Session.expire",
        "Session.retrieve",
    ):
        assert termo not in codigo
