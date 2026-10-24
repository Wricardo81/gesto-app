"""Contrato de confirmacao transacional do agendamento central."""

import ast
from pathlib import Path

import pytest


SERVICO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "agendamento_service.py"
)


def _funcao_central():
    arvore = ast.parse(
        SERVICO.read_text(encoding="utf-8-sig")
    )
    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "criar_novo_agendamento"
    ]
    assert len(funcoes) == 1
    return funcoes[0]


def _bloco_transacional():
    funcao = _funcao_central()
    blocos = [
        no for no in funcao.body
        if isinstance(no, ast.If)
        and isinstance(no.test, ast.Name)
        and no.test.id == "commit"
    ]
    assert len(blocos) == 1
    return blocos[0]


def _chamadas_db(nos):
    chamadas = []
    for no in nos:
        for filho in ast.walk(no):
            if not isinstance(filho, ast.Call):
                continue
            metodo = filho.func
            if (
                isinstance(metodo, ast.Attribute)
                and isinstance(metodo.value, ast.Name)
                and metodo.value.id == "db"
            ):
                chamadas.append(metodo.attr)
    return chamadas


def test_commit_padrao_permanece_true():
    funcao = _funcao_central()
    assert funcao.args.args[-1].arg == "commit"
    assert funcao.args.defaults[-1].value is True


def test_commit_true_confirma_e_atualiza():
    bloco = _bloco_transacional()
    chamadas = _chamadas_db(bloco.body)
    assert chamadas.count("commit") == 1
    assert chamadas.count("refresh") == 1


def test_commit_false_nao_confirma():
    bloco = _bloco_transacional()
    chamadas = _chamadas_db(bloco.orelse)
    assert chamadas.count("flush") == 1
    assert "commit" not in chamadas
    assert "rollback" not in chamadas


def test_outbox_participa_da_mesma_transacao():
    funcao = _funcao_central()

    chamadas = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "criar_ou_obter_evento_outbox"
    ]

    assert len(chamadas) == 1

    argumentos = {
        palavra.arg: palavra.value
        for palavra in chamadas[0].keywords
    }

    assert "commit" in argumentos
    assert isinstance(argumentos["commit"], ast.Constant)
    assert argumentos["commit"].value is False
