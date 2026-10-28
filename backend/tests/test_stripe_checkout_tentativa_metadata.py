import ast
from pathlib import Path
from types import SimpleNamespace

import pytest

ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)

arvore = ast.parse(ROUTER.read_text(encoding="utf-8-sig"))

funcao = next(
    n for n in arvore.body
    if isinstance(n, ast.FunctionDef)
    and n.name == "criar_sessao_checkout_stripe"
)

def test_assinatura_keyword_only():
    assert not funcao.args.args
    assert [a.arg for a in funcao.args.kwonlyargs] == [
        "barbearia", "price_id", "success_url",
        "cancel_url", "plano_codigo", "periodicidade",
        "tentativa_id",
        "idempotency_key",
        "payload_fingerprint_esperado",
        "retornar_parametros",
    ]
    assert funcao.args.kw_defaults[-2].value is None
    assert funcao.args.kw_defaults[-1].value is False


def test_identidade_nas_duas_metadatas():
    destinos = {
        ast.unparse(alvo)
        for n in ast.walk(funcao)
        if isinstance(n, ast.Assign)
        for alvo in n.targets
    }
    assert "parametros_checkout['metadata']['tentativa_id']" in destinos
    assert (
        "parametros_checkout['subscription_data']['metadata']"
        "['tentativa_id']"
    ) in destinos


def test_criacao_continua_unica():
    chamadas = [
        n for n in ast.walk(funcao)
        if isinstance(n, ast.Call)
        and ast.unparse(n.func) == "stripe.checkout.Session.create"
    ]
    assert len(chamadas) == 1


def test_gerador_sem_commit():
    chamadas = {
        ast.unparse(n.func)
        for n in ast.walk(funcao)
        if isinstance(n, ast.Call)
    }
    assert "db.commit" not in chamadas
    assert "db.execute" not in chamadas


def test_tentativa_invalida_rejeitada():
    validacao = [
        n for n in ast.walk(funcao)
        if isinstance(n, ast.If)
        and ast.unparse(n.test) == "tentativa_id is not None"
    ]
    assert len(validacao) == 1
    assert any(
        isinstance(n, ast.Raise)
        for n in ast.walk(validacao[0])
    )


def test_chamadas_comerciais_preservadas():
    central = next(
        n for n in arvore.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "criar_checkout_stripe_para_barbearia"
    )
    ramo = next(
        n for n in central.body
        if isinstance(n, ast.If)
        and "stripe_checkout_reserva_ativa" in ast.unparse(n.test)
    )

    def chamadas(corpo):
        modulo = ast.Module(body=corpo, type_ignores=[])
        return [
            n for n in ast.walk(modulo)
            if isinstance(n, ast.Call)
            and ast.unparse(n.func) == "criar_sessao_checkout_stripe"
        ]

    protegidas = chamadas(ramo.body)
    legadas = chamadas(ramo.orelse)

    preparacoes = []
    criacoes = []

    for chamada in protegidas:
        nomes = {k.arg for k in chamada.keywords}
        assert "tentativa_id" in nomes

        if any(
            k.arg == "retornar_parametros"
            and isinstance(k.value, ast.Constant)
            and k.value.value is True
            for k in chamada.keywords
        ):
            preparacoes.append(chamada)
        else:
            criacoes.append(chamada)

    assert len(preparacoes) == 2
    assert len(criacoes) == 1
    assert len(legadas) == 2

    for chamada in criacoes:
        assert "idempotency_key" in {
            k.arg for k in chamada.keywords
        }

    for chamada in legadas:
        nomes = {k.arg for k in chamada.keywords}
        assert "tentativa_id" not in nomes
        assert "idempotency_key" not in nomes
