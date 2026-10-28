import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)

NOME_FUNCAO = "obter_assinatura_stripe_validada"


def assinatura_simulada(
    *,
    identificador="sub_nova",
    empresa_id="1",
    customer="cus_correto",
    status="active",
):
    return {
        "id": identificador,
        "metadata": {
            "barbearia_id": empresa_id,
        },
        "customer": customer,
        "status": status,
        "current_period_end": 1791000000,
    }


def carregar_consulta(resposta):
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == NOME_FUNCAO
    ]

    assert len(funcoes) == 1, (
        "Funcao obter_assinatura_stripe_validada "
        "ainda nao implementada."
    )

    chamadas = []

    def recuperar(identificador):
        chamadas.append(identificador)
        return resposta

    stripe_falso = SimpleNamespace(
        Subscription=SimpleNamespace(
            retrieve=recuperar,
        )
    )

    ambiente = {
        "stripe": stripe_falso,
        "configurar_stripe": lambda: None,
        "ValueError": ValueError,
        "str": str,
        "int": int,
        "dict": dict,
    }

    funcao = funcoes[0]
    funcao.decorator_list = []

    modulo = ast.fix_missing_locations(
        ast.Module(
            body=[funcao],
            type_ignores=[],
        )
    )

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return ambiente[NOME_FUNCAO], chamadas


def consultar(funcao):
    return funcao(
        subscription_id="sub_nova",
        barbearia_id=1,
        customer_id="cus_correto",
    )


def test_assinatura_valida_pode_ser_consultada():
    funcao, chamadas = carregar_consulta(
        assinatura_simulada()
    )

    resultado = consultar(funcao)

    assert resultado["id"] == "sub_nova"
    assert resultado["status"] == "active"
    assert chamadas == ["sub_nova"]


def test_cancelamento_nao_e_transformado_em_assinatura_ativa():
    funcao, chamadas = carregar_consulta(
        assinatura_simulada(status="canceled")
    )

    resultado = consultar(funcao)

    assert resultado["status"] == "canceled"
    assert chamadas == ["sub_nova"]


def test_subscription_id_divergente_e_rejeitado():
    funcao, chamadas = carregar_consulta(
        assinatura_simulada(identificador="sub_outra")
    )

    with pytest.raises(ValueError):
        consultar(funcao)

    assert chamadas == ["sub_nova"]


def test_empresa_divergente_e_rejeitada():
    funcao, chamadas = carregar_consulta(
        assinatura_simulada(empresa_id="99")
    )

    with pytest.raises(ValueError):
        consultar(funcao)

    assert chamadas == ["sub_nova"]


def test_customer_divergente_e_rejeitado():
    funcao, chamadas = carregar_consulta(
        assinatura_simulada(customer="cus_outra")
    )

    with pytest.raises(ValueError):
        consultar(funcao)

    assert chamadas == ["sub_nova"]
