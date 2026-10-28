"""Testes comportamentais da rota Stripe com dependencias simuladas."""

import ast
import copy
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

import services.stripe_checkout_reserva_snapshot as snapshot_mod
import services.stripe_checkout_reserva_orquestracao as orquestracao_mod


ROTA = (
    Path(__file__).resolve().parents[1]
    / "routers" / "assinatura_stripe_router.py"
)

FP = "a" * 64
SESSAO = "cs_test_833"
TENTATIVA = "tentativa_833"
URL = "https://checkout.stripe.com/c/pay/cs_test_833"


class HTTPTeste(Exception):
    def __init__(self, status_code, detail):
        super().__init__(detail)
        self.status_code = status_code


class BancoComercial:
    def __init__(self):
        self.commits = 0
        self.refreshes = 0

    def commit(self):
        self.commits += 1

    def refresh(self, obj):
        self.refreshes += 1


def compilar_funcao_real():
    fonte = ROTA.read_text(encoding="utf-8-sig")
    arvore = ast.parse(fonte)

    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "criar_checkout_stripe_para_barbearia"
    )

    modulo = ast.Module(
        body=[
            ast.ImportFrom(
                module="__future__",
                names=[ast.alias(name="annotations")],
                level=0,
            ),
            copy.deepcopy(funcao),
        ],
        type_ignores=[],
    )
    ast.fix_missing_locations(modulo)
    return compile(modulo, str(ROTA), "exec")


@pytest.fixture
def funcao_compilada():
    return compilar_funcao_real()


def executar(
    monkeypatch,
    funcao_compilada,
    *,
    situacao="recuperavel",
    fingerprint=FP,
    status_remoto="open",
    id_remoto=SESSAO,
    timeout=False,
    vinculo_comercial=None,
    segunda_leitura=None,
):
    contagem = {
        "preview": 0,
        "criacao": 0,
        "reserva": 0,
        "cas": 0,
        "leituras": 0,
        "retrieve": 0,
    }

    empresa = SimpleNamespace(
        id=15,
        slug="empresa-teste",
        status_assinatura="sem_assinatura",
        stripe_subscription_id=None,
        stripe_checkout_session_id=vinculo_comercial,
        plano_ativo=False,
        gateway_pagamento=None,
        status_pagamento=None,
    )

    banco = BancoComercial()

    registro = {
        "barbearia_id": 15,
        "tentativa_id": TENTATIVA,
        "payload_fingerprint": fingerprint,
        "estado": (
            "reservado" if situacao == "pendente"
            else "sessao_criada"
        ),
        "stripe_checkout_session_id": (
            None if situacao == "pendente" else SESSAO
        ),
        "expira_em": None,
    }

    def criar_checkout(**kwargs):
        if kwargs.get("retornar_parametros") is True:
            contagem["preview"] += 1
            return {
                "mode": "subscription",
                "metadata": {
                    "barbearia_id": "15",
                    "tentativa_id": kwargs.get("tentativa_id"),
                },
                "price": kwargs["price_id"],
            }
        contagem["criacao"] += 1
        raise AssertionError("Criacao Stripe proibida.")

    def reservar(**kwargs):
        contagem["reserva"] += 1
        return "reserva_existente"

    def cas(**kwargs):
        contagem["cas"] += 1
        raise AssertionError("CAS nao deveria executar.")

    def ler(**kwargs):
        contagem["leituras"] += 1
        if situacao == "ausente":
            return "reserva_ausente", None

        dados = dict(registro)
        if contagem["leituras"] >= 2 and segunda_leitura:
            dados.update(segunda_leitura)
        return "reserva_encontrada", dados

    def consultar_remoto(sessao_id):
        contagem["retrieve"] += 1

        if timeout:
            raise TimeoutError("Timeout simulado.")

        return {
            "id": id_remoto,
            "status": status_remoto,
            "mode": "subscription",
            "metadata": {
                "barbearia_id": "15",
                "tentativa_id": TENTATIVA,
            },
            "url": URL,
        }

    class StripeSession:
        @staticmethod
        def retrieve(sessao_id):
            return consultar_remoto(sessao_id)

    stripe_falso = SimpleNamespace(
        checkout=SimpleNamespace(Session=StripeSession),
        error=SimpleNamespace(
            StripeError=type("StripeError", (Exception,), {}),
            InvalidRequestError=type(
                "InvalidRequestError", (Exception,), {}
            ),
        ),
    )

    def modulo_falso(nome, **atributos):
        objeto = types.ModuleType(nome)
        for chave, valor in atributos.items():
            setattr(objeto, chave, valor)
        monkeypatch.setitem(sys.modules, nome, objeto)

    modulo_falso("database", SessaoLocal=lambda: object())
    modulo_falso(
        "services.stripe_checkout_idempotencia",
        gerar_chave_idempotencia_checkout=lambda **kw: "idem_833",
    )
    modulo_falso(
        "services.stripe_checkout_payload_completo",
        gerar_fingerprint_payload_checkout=lambda **kw: FP,
    )
    modulo_falso(
        "services.stripe_checkout_reserva_sql",
        executar_reserva_checkout_isolada=reservar,
    )
    modulo_falso(
        "services.stripe_checkout_reserva_cas",
        executar_registro_sessao_reserva_isolado=cas,
    )

    monkeypatch.setattr(
        snapshot_mod, "consultar_snapshot_reserva_checkout", ler
    )
    monkeypatch.setattr(
        orquestracao_mod, "consultar_snapshot_reserva_checkout", ler
    )

    ambiente = {
        "__name__": "__rota_teste_833__",
        "HTTPException": HTTPTeste,
        "settings": SimpleNamespace(
            stripe_checkout_reserva_ativa=True,
            frontend_base_url="https://example.invalid",
        ),
        "models": SimpleNamespace(
            Barbearia=object,
            ReservaCheckoutStripe=SimpleNamespace(__table__=object()),
        ),
        "Session": object,
        "stripe": stripe_falso,
        "configurar_stripe": lambda: None,
        "obter_plano_assinatura": lambda codigo, periodicidade: (
            SimpleNamespace(
                codigo=codigo,
                periodicidade=periodicidade or "mensal",
            )
        ),
        "obter_price_id_por_plano": lambda *args: "price_teste",
        "criar_sessao_checkout_stripe": criar_checkout,
        "serializar_plano_empresa": (
            lambda obj: {"id": obj.id}
        ),
    }

    exec(funcao_compilada, ambiente)
    resposta = None
    status = 200

    try:
        resposta = ambiente[
            "criar_checkout_stripe_para_barbearia"
        ](
            barbearia=empresa,
            plano_codigo="essencial",
            db=banco,
            origem="admin",
            periodicidade="mensal",
        )
    except HTTPTeste as erro:
        status = erro.status_code

    assert contagem["criacao"] == 0
    assert contagem["reserva"] == 1
    assert contagem["cas"] == 0
    assert banco.commits == 0
    assert banco.refreshes == 0
    assert empresa.plano_ativo is False
    assert empresa.stripe_subscription_id is None
    assert empresa.stripe_checkout_session_id == vinculo_comercial

    return status, resposta, contagem


def test_recuperacao_valida_sem_nova_criacao(
    monkeypatch, funcao_compilada
):
    status, resposta, chamadas = executar(
        monkeypatch, funcao_compilada
    )
    assert status == 200
    assert resposta["checkout_url"] == URL
    assert resposta["checkout_session_id"] == SESSAO
    assert chamadas["retrieve"] == 1
    assert chamadas["leituras"] == 2


@pytest.mark.parametrize(
    "opcoes,consultas",
    [
        ({"situacao": "pendente"}, 0),
        ({"situacao": "ausente"}, 0),
        ({"fingerprint": "b" * 64}, 0),
        ({"vinculo_comercial": "cs_test_outra"}, 0),
        ({"timeout": True}, 1),
        ({"status_remoto": "expired"}, 1),
        ({"status_remoto": "complete"}, 1),
        ({"id_remoto": "cs_test_outra"}, 1),
        (
            {"segunda_leitura": {
                "payload_fingerprint": "b" * 64,
            }},
            0,
        ),
        (
            {"segunda_leitura": {
                "stripe_checkout_session_id": "cs_test_diferente",
            }},
            1,
        ),
    ],
)
def test_bloqueios_sem_criacao_ou_commit(
    monkeypatch, funcao_compilada, opcoes, consultas
):
    status, resposta, chamadas = executar(
        monkeypatch, funcao_compilada, **opcoes
    )
    assert status == 409
    assert resposta is None
    assert chamadas["retrieve"] == consultas


def test_flag_desabilitada_por_padrao_no_codigo():
    fonte = ROTA.read_text(encoding="utf-8-sig")
    assert (
        "getattr(settings, 'stripe_checkout_reserva_ativa', False)"
        in fonte
    )
