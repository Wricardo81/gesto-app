"""
Testes do encerramento transacional da leitura Stripe.

Nao usam banco real ou API Stripe.
"""

import ast
from pathlib import Path

import pytest


SERVICO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_transacao_leitura.py"
)

arvore = ast.parse(
    SERVICO.read_text(encoding="utf-8-sig")
)

ambiente = {}
exec(
    compile(arvore, str(SERVICO), "exec"),
    ambiente,
)

finalizar_leitura = ambiente[
    "consultar_reserva_checkout_sem_lock_pendente"
]


class BancoSimulado:
    def __init__(self, erro_rollback=None):
        self.rollbacks = 0
        self.commits = 0
        self.erro_rollback = erro_rollback

    def rollback(self):
        self.rollbacks += 1
        if self.erro_rollback is not None:
            raise self.erro_rollback

    def commit(self):
        self.commits += 1


class LeituraSimulada:
    def __init__(self, decisao, erro=None):
        self.decisao = decisao
        self.erro = erro
        self.chamadas = 0
        self.argumentos = None

    def __call__(self, **kwargs):
        self.chamadas += 1
        self.argumentos = kwargs

        if self.erro is not None:
            raise self.erro

        return self.decisao


def executar_caso(
    banco,
    leitura,
    conferir=lambda **kwargs: "bloquear",
):
    return finalizar_leitura(
        db=banco,
        modelo=object,
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint="a" * 64,
        conferir_reserva=conferir,
        consultar_reserva=leitura,
    )


@pytest.mark.parametrize(
    "decisao",
    [
        "reserva_ausente",
        "reutilizacao_compativel",
        "recuperar_sessao",
        "aguardar_reconciliacao",
        "bloquear",
        "erro_persistencia",
    ],
)
def test_transacao_encerrada_antes_do_retorno(decisao):
    banco = BancoSimulado()
    leitura = LeituraSimulada(decisao)

    resultado = executar_caso(banco, leitura)

    assert resultado == decisao
    assert leitura.chamadas == 1
    assert leitura.argumentos["db"] is banco
    assert banco.rollbacks == 1
    assert banco.commits == 0


def test_rollback_falhou_nao_entrega_decisao_positiva():
    banco = BancoSimulado(
        erro_rollback=RuntimeError("falha simulada")
    )

    resultado = executar_caso(
        banco,
        LeituraSimulada("reutilizacao_compativel"),
    )

    assert resultado == "erro_persistencia"
    assert banco.rollbacks == 1


def test_excecao_na_leitura_nao_escapa():
    banco = BancoSimulado()
    leitura = LeituraSimulada(
        None,
        erro=RuntimeError("erro de leitura simulado"),
    )

    assert executar_caso(
        banco, leitura
    ) == "erro_persistencia"

    assert banco.rollbacks == 1


def test_excecao_e_rollback_falhando_bloqueiam():
    banco = BancoSimulado(
        erro_rollback=RuntimeError("rollback falhou"),
    )

    leitura = LeituraSimulada(
        None,
        erro=RuntimeError("consulta falhou"),
    )

    assert executar_caso(
        banco, leitura
    ) == "erro_persistencia"


@pytest.mark.parametrize(
    "retorno",
    [
        None,
        "",
        "autorizar_checkout",
        "criar_sessao",
        True,
    ],
)
def test_decisao_inesperada_bloqueada(retorno):
    banco = BancoSimulado()

    assert executar_caso(
        banco, LeituraSimulada(retorno)
    ) == "bloquear"

    assert banco.rollbacks == 1
    assert banco.commits == 0


def test_dependencia_leitura_invalida_nao_consulta():
    banco = BancoSimulado()

    assert finalizar_leitura(
        db=banco,
        modelo=object,
        barbearia_id=15,
        tentativa_id="t1",
        payload_fingerprint="a" * 64,
        conferir_reserva=lambda **kwargs: "bloquear",
        consultar_reserva=None,
    ) == "bloquear"

    assert banco.rollbacks == 0


def test_dependencia_conferencia_invalida_nao_consulta():
    banco = BancoSimulado()
    leitura = LeituraSimulada("reutilizacao_compativel")

    assert executar_caso(
        banco, leitura, conferir=None
    ) == "bloquear"

    assert leitura.chamadas == 0


def test_servico_nao_executa_stripe_ou_commit():
    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "consultar_reserva_checkout_sem_lock_pendente"
    )

    chamadas = {
        ast.unparse(no.func)
        for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
    }

    assert "db.commit" not in chamadas
    assert "stripe.checkout.Session.create" not in chamadas
    assert "stripe.checkout.Session.retrieve" not in chamadas
