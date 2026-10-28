"""
Testes da maquina de estados da reserva Stripe.

Nao usam banco nem API Stripe.
"""

import ast
from pathlib import Path

import pytest


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_contrato.py"
)

arvore = ast.parse(ARQUIVO.read_text(encoding="utf-8-sig"))

funcoes = [
    no for no in arvore.body
    if isinstance(no, ast.FunctionDef)
    and no.name == "decidir_transicao_reserva_checkout"
]

assert len(funcoes) == 1

ambiente = {}
exec(
    compile(
        ast.fix_missing_locations(
            ast.Module(body=funcoes, type_ignores=[])
        ),
        str(ARQUIVO),
        "exec",
    ),
    ambiente,
)

decidir = ambiente["decidir_transicao_reserva_checkout"]


@pytest.mark.parametrize(
    "estado,atual,recebida,evento,autorizada,esperado",
    [
        (None, None, "t1", "solicitar", False, "reservar"),
        (None, None, "t1", "sessao_criada", False, "bloquear"),
        (None, "t0", "t1", "solicitar", False, "bloquear"),
        ("reservado", "t1", "t1", "solicitar", False, "reutilizar_reserva"),
        ("reservado", "t1", "t2", "solicitar", False, "bloquear"),
        ("reservado", "t1", "t1", "sessao_criada", False, "registrar_sessao"),
        ("reservado", "t1", "t2", "sessao_criada", False, "bloquear"),
        ("reservado", None, "t1", "solicitar", False, "bloquear"),
        ("sessao_criada", "t1", "t1", "solicitar", False, "reutilizar_sessao"),
        ("sessao_criada", "t1", "t2", "solicitar", False, "bloquear"),
        ("sessao_criada", "t1", "t2", "sessao_criada", False, "bloquear"),
        ("expirada", "t1", "t2", "recuperar", False, "bloquear"),
        ("expirada", "t1", "t2", "recuperar", True, "substituir_reserva"),
        ("expirada", "t1", "t1", "recuperar", True, "bloquear"),
        ("expirada", "t1", "t2", "solicitar", True, "bloquear"),
        ("expirada", "t1", "t2", "sessao_criada", True, "bloquear"),
        ("concluida", "t1", "t2", "recuperar", True, "bloquear"),
        ("desconhecido", "t1", "t1", "solicitar", False, "bloquear"),
        (None, None, None, "solicitar", False, "bloquear"),
        (None, None, "t1", "recuperar", True, "bloquear"),
        ("reservado", "t1", "t2", "solicitar", True, "bloquear"),
        ("expirada", "t1", "t2", "recuperar", "sim", "bloquear"),
    ],
)
def test_transicoes(
    estado, atual, recebida, evento, autorizada, esperado
):
    resultado = decidir(
        estado_atual=estado,
        tentativa_atual=atual,
        tentativa_recebida=recebida,
        evento=evento,
        recuperacao_autorizada=autorizada,
    )

    assert resultado == esperado
    assert resultado not in {
        "confirmar_pagamento",
        "liberar_acesso",
        "criar_sessao_stripe",
    }


def test_funcao_nao_possui_operacoes_externas():
    codigo = ast.unparse(funcoes[0])

    for proibido in (
        "db.commit",
        "db.execute",
        "stripe.checkout",
        "Session.create",
        "Session.retrieve",
        "Session.expire",
    ):
        assert proibido not in codigo


def test_decisao_nao_altera_entradas():
    dados = {
        "estado_atual": "expirada",
        "tentativa_atual": "t1",
        "tentativa_recebida": "t2",
        "evento": "recuperar",
        "recuperacao_autorizada": True,
    }

    copia = dados.copy()

    assert decidir(**dados) == "substituir_reserva"
    assert dados == copia
