"""Contratos financeiros entre o servico central e o painel SaaS."""

import ast
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest


BACKEND = Path(__file__).resolve().parents[1]


def carregar_calculo(caminho):
    arquivo = BACKEND / caminho
    arvore = ast.parse(
        arquivo.read_text(encoding="utf-8-sig"),
        filename=str(arquivo),
    )
    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "calcular_acesso_financeiro"
    ]
    assert len(funcoes) == 1

    modulo = ast.Module(body=[funcoes[0]], type_ignores=[])
    ast.fix_missing_locations(modulo)

    ambiente = {
        "date": date,
        "models": SimpleNamespace(Barbearia=object),
    }
    exec(compile(modulo, str(arquivo), "exec"), ambiente)
    return ambiente["calcular_acesso_financeiro"]


CENTRAL = carregar_calculo(
    "services/acesso_tenant_service.py"
)
SAAS = carregar_calculo(
    "routers/saas_router.py"
)


@pytest.mark.parametrize(
    "nome,status,dias_atraso,tolerancia,esperado",
    [
        ("em_dia_sem_vencimento", "em_dia", None, 3, True),
        ("em_dia_no_vencimento", "em_dia", 0, 3, True),
        ("em_dia_1_dia_atraso", "em_dia", 1, 3, True),
        ("em_dia_3_dias_atraso", "em_dia", 3, 3, True),
        ("em_dia_4_dias_atraso", "em_dia", 4, 3, False),
        ("cancelado", "cancelado", None, 3, False),
        ("vencido", "vencido", None, 3, False),
        ("teste_10_dias_atraso", "teste", 10, 3, True),
        ("sem_tolerancia", "em_dia", 1, 0, False),
        ("status_vazio", "", None, 3, True),
    ],
)
def test_decisao_financeira_consistente(
    nome, status, dias_atraso, tolerancia, esperado
):
    hoje = date.today()
    vencimento = (
        None
        if dias_atraso is None
        else hoje - timedelta(days=dias_atraso)
    )
    empresa = SimpleNamespace(
        status_pagamento=status,
        vencimento_plano=vencimento,
        dias_tolerancia=tolerancia,
    )

    central = CENTRAL(empresa)
    saas = SAAS(empresa)

    assert central["acesso_financeiro_ativo"] is esperado, nome
    assert saas["acesso_financeiro_ativo"] is esperado, nome
    assert central["pagamento_vencido"] == saas["pagamento_vencido"]
    assert central["dias_em_atraso"] == saas["dias_em_atraso"]


def test_contratos_de_resposta_preservados():
    empresa = SimpleNamespace(
        status_pagamento="em_dia",
        vencimento_plano=None,
        dias_tolerancia=3,
    )

    assert set(CENTRAL(empresa)) == {
        "status_pagamento",
        "pagamento_vencido",
        "dias_em_atraso",
        "dias_tolerancia",
        "acesso_financeiro_ativo",
    }

    assert set(SAAS(empresa)) == {
        "pagamento_vencido",
        "dias_em_atraso",
        "acesso_financeiro_ativo",
    }
