"""
BITSAGENDA_CHECKOUT_CONSULTA_VALIDADA_TESTES_V1
Testes isolados da implementacao real.
"""

import ast
from pathlib import Path
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest


CAMINHO = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)

ARVORE = ast.parse(CAMINHO.read_text(encoding="utf-8-sig"))

NOMES = {
    "decidir_recuperacao_checkout_stripe",
    "avaliar_expiracao_checkout_stripe",
    "consultar_checkout_stripe_validado",
}

FUNCOES = [
    no for no in ARVORE.body
    if isinstance(no, ast.FunctionDef) and no.name in NOMES
]

assert {no.name for no in FUNCOES} == NOMES


class HTTPExceptionSimulada(Exception):
    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code


class StripeErro(Exception):
    pass


class StripeSimulado:
    def __init__(self):
        self.sessao = None
        self.chamadas = 0
        self.falhar = False

    def retrieve(self, sessao_id):
        self.chamadas += 1

        if self.falhar:
            raise StripeErro("Falha simulada")

        return self.sessao


@pytest.fixture
def contexto():
    stripe = StripeSimulado()

    ambiente = {
        "HTTPException": HTTPExceptionSimulada,
        "datetime": datetime,
        "UTC": UTC,
        "configurar_stripe": lambda: None,
        "stripe": SimpleNamespace(
            checkout=SimpleNamespace(Session=stripe),
            error=SimpleNamespace(StripeError=StripeErro),
        ),
    }

    modulo = ast.fix_missing_locations(
        ast.Module(body=FUNCOES, type_ignores=[])
    )

    exec(compile(modulo, str(CAMINHO), "exec"), ambiente)

    empresa = SimpleNamespace(
        id=15,
        stripe_checkout_session_id="cs_atual",
        status_assinatura="checkout_criado",
        status_pagamento="pendente",
        plano_ativo=False,
        plano_codigo="essencial",
    )

    return (
        ambiente["consultar_checkout_stripe_validado"],
        stripe,
        empresa,
    )


def configurar_sessao(stripe, **alteracoes):
    sessao = {
        "id": "cs_atual",
        "mode": "subscription",
        "status": "open",
        "subscription": None,
        "url": "https://checkout.example.invalid/sessao",
        "metadata": {"barbearia_id": "15"},
    }

    sessao.update(alteracoes)
    stripe.sessao = sessao


@pytest.mark.parametrize(
    "status,assinatura,decisao",
    [
        ("open", None, "reutilizar"),
        ("complete", "sub_123", "reconciliar"),
        ("expired", None, "verificar_expiracao"),
        ("expired", "sub_123", "reconciliar"),
    ],
)
def test_consulta_valida_estados(
    contexto, status, assinatura, decisao
):
    consultar, stripe, empresa = contexto

    configurar_sessao(
        stripe,
        status=status,
        subscription=assinatura,
    )

    resultado = consultar(
        barbearia=empresa,
        sessao_id="cs_atual",
    )

    assert resultado["decisao"] == decisao
    assert stripe.chamadas == 1

    assert empresa.status_assinatura == "checkout_criado"
    assert empresa.status_pagamento == "pendente"
    assert empresa.plano_ativo is False
    assert empresa.plano_codigo == "essencial"


def test_sessao_diferente_e_bloqueada(contexto):
    consultar, stripe, empresa = contexto
    configurar_sessao(stripe)

    with pytest.raises(HTTPExceptionSimulada) as erro:
        consultar(barbearia=empresa, sessao_id="cs_antiga")

    assert erro.value.status_code == 409
    assert stripe.chamadas == 0


@pytest.mark.parametrize(
    "alteracoes",
    [
        {"id": "cs_outra"},
        {"mode": "payment"},
        {"metadata": {"barbearia_id": "99"}},
        {"metadata": {}},
        {"status": "desconhecido"},
    ],
)
def test_sessao_invalida_e_bloqueada(contexto, alteracoes):
    consultar, stripe, empresa = contexto
    configurar_sessao(stripe, **alteracoes)

    with pytest.raises(HTTPExceptionSimulada) as erro:
        consultar(barbearia=empresa, sessao_id="cs_atual")

    assert erro.value.status_code == 409


def test_falha_stripe_nao_modifica_empresa(contexto):
    consultar, stripe, empresa = contexto
    stripe.falhar = True

    with pytest.raises(HTTPExceptionSimulada) as erro:
        consultar(barbearia=empresa, sessao_id="cs_atual")

    assert erro.value.status_code == 502
    assert empresa.stripe_checkout_session_id == "cs_atual"
    assert empresa.plano_ativo is False


def test_url_apenas_para_sessao_aberta(contexto):
    consultar, stripe, empresa = contexto
    configurar_sessao(stripe, status="open")

    aberta = consultar(barbearia=empresa, sessao_id="cs_atual")
    assert aberta["url"] is not None

    configurar_sessao(stripe, status="complete")
    concluida = consultar(barbearia=empresa, sessao_id="cs_atual")
    assert concluida["url"] is None

@pytest.mark.parametrize(
    "expiracao,esperado",
    [
        (1790000000, 1790000000),
        (None, None),
        (0, None),
        (-1, None),
        ("1790000000", None),
        (True, None),
    ],
)
def test_expires_at_consulta_validada(
    contexto, expiracao, esperado
):
    consultar, stripe, empresa = contexto

    configurar_sessao(
        stripe,
        status="expired",
        expires_at=expiracao,
    )

    estado_anterior = (
        empresa.status_assinatura,
        empresa.status_pagamento,
        empresa.plano_ativo,
        empresa.plano_codigo,
        empresa.stripe_checkout_session_id,
    )

    resultado = consultar(
        barbearia=empresa,
        sessao_id="cs_atual",
    )

    assert resultado["decisao"] == "verificar_expiracao"
    assert resultado["expires_at"] == esperado

    assert (
        empresa.status_assinatura,
        empresa.status_pagamento,
        empresa.plano_ativo,
        empresa.plano_codigo,
        empresa.stripe_checkout_session_id,
    ) == estado_anterior


def test_expiracao_nao_confirma_pagamento(contexto):
    consultar, stripe, empresa = contexto

    configurar_sessao(
        stripe,
        status="expired",
        expires_at=1790000000,
    )

    resultado = consultar(
        barbearia=empresa,
        sessao_id="cs_atual",
    )

    assert resultado["decisao"] == "verificar_expiracao"
    assert resultado["url"] is None
    assert empresa.plano_ativo is False
    assert empresa.status_pagamento == "pendente"

@pytest.mark.parametrize(
    "status,expires_at,assinatura,esperado",
    [
        (
            "expired", 1000, None,
            "candidata_verificacao_final"
        ),
        (
            "expired", None, None,
            "bloquear"
        ),
        (
            "expired", 4102444800, None,
            "bloquear"
        ),
        (
            "expired", 1000, "sub_123",
            "nao_aplicavel"
        ),
        (
            "open", 1000, None,
            "nao_aplicavel"
        ),
        (
            "complete", 1000, None,
            "nao_aplicavel"
        ),
    ],
)
def test_elegibilidade_expiracao_integrada(
    contexto, status, expires_at, assinatura, esperado
):
    consultar, stripe, empresa = contexto

    configurar_sessao(
        stripe,
        status=status,
        expires_at=expires_at,
        subscription=assinatura,
    )

    anterior = (
        empresa.status_assinatura,
        empresa.status_pagamento,
        empresa.plano_ativo,
        empresa.plano_codigo,
        empresa.stripe_checkout_session_id,
    )

    resposta = consultar(
        barbearia=empresa,
        sessao_id="cs_atual",
    )

    assert resposta["elegibilidade_expiracao"] == esperado

    assert (
        empresa.status_assinatura,
        empresa.status_pagamento,
        empresa.plano_ativo,
        empresa.plano_codigo,
        empresa.stripe_checkout_session_id,
    ) == anterior

    if status == "expired":
        assert resposta["url"] is None
