import ast
from pathlib import Path

ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)

arvore = ast.parse(
    ROUTER.read_text(encoding="utf-8-sig")
)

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


def _chamadas():
    return [
        (n.lineno, ast.unparse(n.func))
        for n in ast.walk(
            ast.Module(body=ramo.body, type_ignores=[])
        )
        if isinstance(n, ast.Call)
    ]


def test_integracao_desabilitada_por_padrao():
    assert ast.unparse(ramo.test) == (
        "getattr(settings, 'stripe_checkout_reserva_ativa', False)"
    )


def test_fluxo_antigo_preservado_no_else():
    assert len(ramo.orelse) == 1
    assert isinstance(ramo.orelse[0], ast.Try)

    chamadas = [
        n for n in ast.walk(ramo.orelse[0])
        if isinstance(n, ast.Call)
        and ast.unparse(n.func) == "criar_sessao_checkout_stripe"
    ]
    assert len(chamadas) == 2


def test_reserva_precede_criacao_stripe():
    chamadas = _chamadas()

    reserva = [
        linha for linha, nome in chamadas
        if nome == "executar_reserva_checkout_isolada"
    ]
    gerador = [
        linha for linha, nome in chamadas
        if nome == "criar_sessao_checkout_stripe"
    ]

    assert len(reserva) == 1
    assert len(gerador) == 3

    # Primeira chamada apenas prepara parametros.
    assert gerador[0] < reserva[0] < gerador[1]


def test_cas_acontece_apos_criacao():
    chamadas = _chamadas()

    gerador = [
        linha for linha, nome in chamadas
        if nome == "criar_sessao_checkout_stripe"
    ]
    cas = [
        linha for linha, nome in chamadas
        if nome == "executar_registro_sessao_reserva_isolado"
    ]

    assert len(cas) == 1
    assert gerador[-1] < cas[0]


def test_resultados_da_reserva_e_cas_sao_verificados():
    condicoes = [
        ast.unparse(n.test)
        for n in ast.walk(ramo)
        if isinstance(n, ast.If)
    ]

    assert "resultado_reserva != 'reserva_conquistada'" in condicoes
    assert "resultado_cas != 'sessao_registrada'" in condicoes


def test_novo_ramo_nao_repete_customer_invalido():
    chamadas = _chamadas()
    nomes = [nome for _, nome in chamadas]

    assert "limpar_customer_stripe_invalido" not in nomes

# BITSAGENDA_INTEGRACAO_EXECUCAO_797

import copy as _copy_797
import sys as _sys_797
import types as _types_797
import pytest as _pytest_797


class _HTTP797(Exception):
    def __init__(self, status_code, detail):
        self.status_code = status_code
        super().__init__(detail)


def _executar_ramo_797(
    monkeypatch,
    resultado_reserva="reserva_conquistada",
    resultado_cas="sessao_registrada",
    falha_stripe=False,
):
    arvore_local = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig")
    )
    central_local = next(
        n for n in arvore_local.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "criar_checkout_stripe_para_barbearia"
    )
    ramo_local = next(
        n for n in central_local.body
        if isinstance(n, ast.If)
        and "stripe_checkout_reserva_ativa" in ast.unparse(n.test)
    )

    corpo = _copy_797.deepcopy(ramo_local.body)
    corpo.append(
        ast.Return(value=ast.Name(id="checkout", ctx=ast.Load()))
    )
    funcao = ast.FunctionDef(
        name="_fluxo_797",
        args=ast.arguments(
            posonlyargs=[], args=[], vararg=None,
            kwonlyargs=[], kw_defaults=[], kwarg=None,
            defaults=[],
        ),
        body=corpo,
        decorator_list=[],
    )
    modulo = ast.fix_missing_locations(
        ast.Module(body=[funcao], type_ignores=[])
    )

    chamadas = {
        "preflight": [], "reserva": [], "stripe": [], "cas": []
    }
    comercial = object()

    def gerador(**kwargs):
        if kwargs.get("retornar_parametros"):
            chamadas["preflight"].append(kwargs)
            return {
                "mode": "subscription",
                "metadata": {
                    "tentativa_id": kwargs["tentativa_id"]
                },
                "subscription_data": {
                    "metadata": {
                        "tentativa_id": kwargs["tentativa_id"]
                    }
                },
                "customer": "cus_test_123",
                "idempotency_key": kwargs["idempotency_key"],
            }

        chamadas["stripe"].append(kwargs)
        if falha_stripe:
            raise RuntimeError("Falha Stripe simulada")
        return _types_797.SimpleNamespace(
            id="cs_test_797",
            url="https://example.test/checkout",
        )

    def reservar(**kwargs):
        chamadas["reserva"].append(kwargs)
        return resultado_reserva

    def registrar(**kwargs):
        chamadas["cas"].append(kwargs)
        return resultado_cas

    servicos = _types_797.ModuleType("services")
    servicos.__path__ = []
    monkeypatch.setitem(_sys_797.modules, "services", servicos)

    simulados = {
        "database": {"SessaoLocal": lambda: object()},
        "services.stripe_checkout_idempotencia": {
            "gerar_chave_idempotencia_checkout":
                lambda **kwargs: "bitsagenda-checkout-v1-" + "a" * 64,
        },
        "services.stripe_checkout_payload_completo": {
            "gerar_fingerprint_payload_checkout":
                lambda **kwargs: "b" * 64,
        },
        "services.stripe_checkout_reserva_sql": {
            "executar_reserva_checkout_isolada": reservar,
        },
        "services.stripe_checkout_reserva_cas": {
            "executar_registro_sessao_reserva_isolado": registrar,
        },
    }

    for nome, atributos in simulados.items():
        modulo_simulado = _types_797.ModuleType(nome)
        for atributo, valor in atributos.items():
            setattr(modulo_simulado, atributo, valor)
        monkeypatch.setitem(
            _sys_797.modules, nome, modulo_simulado
        )

    ambiente = {
        "db": comercial,
        "barbearia": _types_797.SimpleNamespace(
            id=15, slug="teste",
            stripe_customer_id="cus_test_123",
        ),
        "price_id": "price_test_123",
        "success_url": "https://example.test/sucesso",
        "cancel_url": "https://example.test/cancelar",
        "plano": _types_797.SimpleNamespace(
            codigo="essencial", periodicidade="mensal",
        ),
        "models": _types_797.SimpleNamespace(
            ReservaCheckoutStripe=_types_797.SimpleNamespace(
                __table__=object()
            )
        ),
        "HTTPException": _HTTP797,
        "criar_sessao_checkout_stripe": gerador,
    }

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )
    return ambiente["_fluxo_797"], chamadas, comercial


def test_797_fluxo_sucesso(monkeypatch):
    executar, chamadas, comercial = _executar_ramo_797(
        monkeypatch
    )
    checkout = executar()

    assert checkout.id == "cs_test_797"
    assert [
        len(chamadas[n])
        for n in ("preflight", "reserva", "stripe", "cas")
    ] == [1, 1, 1, 1]
    assert chamadas["reserva"][0]["db_comercial"] is comercial
    assert chamadas["cas"][0]["db_comercial"] is comercial
    assert chamadas["cas"][0]["sessao_id"] == checkout.id
    assert (
        chamadas["stripe"][0]["payload_fingerprint_esperado"]
        == chamadas["reserva"][0]["payload_fingerprint"]
    )


@_pytest_797.mark.parametrize("resultado", [
    "reserva_existente", "resultado_invalido",
    "erro_persistencia", "erro_isolamento",
])
def test_797_reserva_recusada_bloqueia(monkeypatch, resultado):
    executar, chamadas, _ = _executar_ramo_797(
        monkeypatch, resultado_reserva=resultado
    )
    with _pytest_797.raises(_HTTP797) as erro:
        executar()

    assert erro.value.status_code == 409
    assert len(chamadas["reserva"]) == 1
    assert chamadas["stripe"] == []
    assert chamadas["cas"] == []


def test_797_falha_stripe_sem_retry(monkeypatch):
    executar, chamadas, _ = _executar_ramo_797(
        monkeypatch, falha_stripe=True
    )
    with _pytest_797.raises(_HTTP797) as erro:
        executar()

    assert erro.value.status_code == 409
    assert len(chamadas["stripe"]) == 1
    assert chamadas["cas"] == []


@_pytest_797.mark.parametrize("resultado", [
    "reserva_nao_atualizada", "resultado_invalido",
    "erro_persistencia", "erro_isolamento",
])
def test_797_falha_cas_sem_retry(monkeypatch, resultado):
    executar, chamadas, _ = _executar_ramo_797(
        monkeypatch, resultado_cas=resultado
    )
    with _pytest_797.raises(_HTTP797) as erro:
        executar()

    assert erro.value.status_code == 409
    assert len(chamadas["stripe"]) == 1
    assert len(chamadas["cas"]) == 1


def test_797_identidade_consistente(monkeypatch):
    executar, chamadas, _ = _executar_ramo_797(
        monkeypatch
    )
    executar()

    tentativas = [
        chamadas[n][0]["tentativa_id"]
        for n in ("preflight", "reserva", "stripe", "cas")
    ]
    assert len(set(tentativas)) == 1
    assert (
        chamadas["preflight"][0]["idempotency_key"]
        == chamadas["stripe"][0]["idempotency_key"]
    )
