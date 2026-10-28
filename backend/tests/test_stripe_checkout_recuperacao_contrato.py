"""
Contrato de recuperacao de checkout Stripe.

BITSAGENDA_CHECKOUT_RECUPERACAO_CONTRATO_V1

Estes testes descrevem as regras desejadas.
Nao executam Stripe, banco de dados ou webhooks.
"""

import ast
from pathlib import Path

import pytest


_ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)

_ARVORE = ast.parse(
    _ROUTER.read_text(encoding="utf-8-sig")
)

_FUNCAO = next(
    no for no in _ARVORE.body
    if isinstance(no, ast.FunctionDef)
    and no.name == "decidir_recuperacao_checkout_stripe"
)

assert not any(
    isinstance(no, (ast.Call, ast.Await))
    for no in ast.walk(_FUNCAO)
    if isinstance(no, ast.Await)
), "Funcao de recuperacao nao deve executar operacoes assincronas."

_AMBIENTE = {}

exec(
    compile(
        ast.fix_missing_locations(
            ast.Module(body=[_FUNCAO], type_ignores=[])
        ),
        str(_ROUTER),
        "exec",
    ),
    _AMBIENTE,
)

FUNCAO_REAL = _AMBIENTE["decidir_recuperacao_checkout_stripe"]



def decidir_recuperacao(
    *,
    sessao_esperada,
    sessao_recebida,
    status_sessao,
    assinatura_id=None,
):
    """
    Executa a implementacao real extraida do router.
    Nao importa dependencias externas nem chama Stripe.
    """
    return FUNCAO_REAL(
        sessao_esperada=sessao_esperada,
        sessao_recebida=sessao_recebida,
        status_sessao=status_sessao,
        assinatura_id=assinatura_id,
    )


@pytest.mark.parametrize(
    "status,assinatura,esperado",
    [
        ("open", None, "reutilizar"),
        ("complete", "sub_123", "reconciliar"),
        ("complete", None, "reconciliar"),
        ("expired", None, "verificar_expiracao"),
        ("expired", "sub_123", "reconciliar"),
        ("unknown", None, "bloquear"),
    ],
)
def test_decisao_por_estado_da_sessao(
    status, assinatura, esperado
):
    resultado = decidir_recuperacao(
        sessao_esperada="cs_atual",
        sessao_recebida="cs_atual",
        status_sessao=status,
        assinatura_id=assinatura,
    )

    assert resultado == esperado


def test_sessao_diferente_nao_pode_ser_recuperada():
    resultado = decidir_recuperacao(
        sessao_esperada="cs_atual",
        sessao_recebida="cs_antiga",
        status_sessao="open",
    )

    assert resultado == "bloquear"


def test_sessao_sem_identificador_nao_e_recuperada():
    resultado = decidir_recuperacao(
        sessao_esperada="cs_atual",
        sessao_recebida=None,
        status_sessao="open",
    )

    assert resultado == "bloquear"


def test_sessao_sem_vinculo_local_nao_e_recuperada():
    resultado = decidir_recuperacao(
        sessao_esperada=None,
        sessao_recebida="cs_123",
        status_sessao="open",
    )

    assert resultado == "bloquear"


def test_consulta_nao_confirma_pagamento():
    for status in ("open", "complete", "expired", "unknown"):
        resultado = decidir_recuperacao(
            sessao_esperada="cs_atual",
            sessao_recebida="cs_atual",
            status_sessao=status,
        )

        assert resultado not in {
            "ativar_plano",
            "confirmar_pagamento",
        }


def test_resultado_desconhecido_e_bloqueado():
    resultado = decidir_recuperacao(
        sessao_esperada="cs_atual",
        sessao_recebida="cs_atual",
        status_sessao=None,
    )

    assert resultado == "bloquear"
