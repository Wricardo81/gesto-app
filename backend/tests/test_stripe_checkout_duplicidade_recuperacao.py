import ast
import copy
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


class InicioCheckoutExterno(Exception):
    pass


def carregar_checkout(consulta, vinculo, chamadas):
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo)

    encontrados = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "criar_checkout_stripe_para_barbearia"
    ]
    assert len(encontrados) == 1

    original = encontrados[0]

    pontos = [
        i for i, no in enumerate(original.body)
        if isinstance(no, ast.Expr)
        and isinstance(no.value, ast.Call)
        and isinstance(no.value.func, ast.Name)
        and no.value.func.id == "configurar_stripe"
    ]
    assert len(pontos) == 1

    funcao = copy.deepcopy(original)
    funcao.decorator_list = []
    funcao.returns = None

    for argumento in (
        funcao.args.posonlyargs
        + funcao.args.args
        + funcao.args.kwonlyargs
    ):
        argumento.annotation = None

    if funcao.args.vararg:
        funcao.args.vararg.annotation = None
    if funcao.args.kwarg:
        funcao.args.kwarg.annotation = None

    barreira = ast.parse(
        "raise InicioCheckoutExterno()"
    ).body[0]

    funcao.body = funcao.body[:pontos[0]] + [barreira]

    modulo = ast.fix_missing_locations(
        ast.Module(body=[funcao], type_ignores=[])
    )

    def consultar(*, barbearia, sessao_id):
        chamadas.append(("consulta", sessao_id))
        return dict(consulta)

    def verificar(*, barbearia, consulta):
        chamadas.append(("vinculo", consulta.get("decisao")))
        return vinculo

    ambiente = {
        "HTTPException": HTTPException,
        "InicioCheckoutExterno": InicioCheckoutExterno,
        "consultar_checkout_stripe_validado": consultar,
        "verificar_vinculo_local_checkout_expirado": verificar,
        "serializar_plano_empresa": lambda empresa: {
            "id": empresa.id
        },
    }

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return ambiente["criar_checkout_stripe_para_barbearia"]


CENARIOS = [
    ("active", "sub_ativa", True, "", "HTTP 409", None, None),
    ("trialing", "sub_trial", True, "", "HTTP 409", None, None),
    ("past_due", "sub_pendente", False, "", "HTTP 409", None, None),
    ("unpaid", "sub_inadimplente", False, "", "HTTP 409", None, None),
    ("active", "", True, "", "HTTP 409", None, None),
    ("nova", "", False, "", "ELEGIVEL", None, None),
    ("canceled", "sub_antiga", False, "", "ELEGIVEL", None, None),
    ("incomplete_expired", "sub_antiga", False, "", "ELEGIVEL", None, None),
    (
        "checkout_criado", "", False, "cs_pendente",
        "RECUPERADO",
        {
            "decisao": "reutilizar",
            "url": "https://checkout.example.invalid/recuperado",
            "sessao_id": "cs_pendente",
        },
        None,
    ),
    (
        "checkout_criado", "", False, "cs_pendente",
        "HTTP 409",
        {"decisao": "verificar_expiracao", "sessao_id": "cs_pendente"},
        "reconciliar",
    ),
    (
        "checkout_criado", "", False, "cs_pendente",
        "HTTP 409",
        {"decisao": "verificar_expiracao", "sessao_id": "cs_pendente"},
        "verificacao_local_aprovada",
    ),
    (
        "checkout_criado", "", False, "cs_pendente",
        "HTTP 409",
        {"decisao": "bloquear", "sessao_id": "cs_pendente"},
        None,
    ),
]


@pytest.mark.parametrize(
    "status,assinatura,ativo,sessao,esperado,consulta,vinculo",
    CENARIOS,
)
def test_duplicidade_e_recuperacao_antes_de_criar_stripe(
    status, assinatura, ativo, sessao, esperado, consulta, vinculo
):
    chamadas = []
    checkout = carregar_checkout(consulta or {}, vinculo, chamadas)

    empresa = SimpleNamespace(
        id=1,
        slug="empresa-teste",
        status_assinatura=status,
        stripe_subscription_id=assinatura,
        plano_ativo=ativo,
        stripe_checkout_session_id=sessao,
    )

    try:
        resposta = checkout(
            barbearia=empresa,
            plano_codigo="profissional",
            db=object(),
            periodicidade="mensal",
        )
        resultado = "RECUPERADO"
    except InicioCheckoutExterno:
        resposta = None
        resultado = "ELEGIVEL"
    except HTTPException as erro:
        resposta = erro.detail
        resultado = f"HTTP {erro.status_code}"

    assert resultado == esperado

    if resultado == "RECUPERADO":
        assert resposta["checkout_session_id"] == sessao
        assert resposta["checkout_url"]
        assert chamadas == [("consulta", sessao)]
    elif resultado == "ELEGIVEL":
        assert not chamadas
    elif not sessao:
        assert not chamadas
