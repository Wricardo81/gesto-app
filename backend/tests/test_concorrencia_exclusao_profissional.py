"""Caracteriza bloqueios de linha na criacao e exclusao.

Estes testes verificam a construcao das consultas.
A concorrencia efetiva exige PostgreSQL e sera testada
separadamente.
"""

from pathlib import Path
import ast

import pytest


BASE = Path(__file__).resolve().parents[1] / "services"


def obter_funcao(arquivo, nome):
    origem = (BASE / arquivo).read_text(
        encoding="utf-8-sig"
    )

    arvore = ast.parse(origem)

    funcoes = [
        node for node in arvore.body
        if isinstance(node, ast.FunctionDef)
        and node.name == nome
    ]

    assert len(funcoes) == 1
    return funcoes[0]


def consultas_profissional(funcao):
    consultas = []

    for node in ast.walk(funcao):
        if not isinstance(node, ast.Call):
            continue

        if not isinstance(node.func, ast.Attribute):
            continue

        if node.func.attr != "query":
            continue

        nomes = []

        for argumento in node.args:
            if isinstance(argumento, ast.Attribute):
                if (
                    isinstance(argumento.value, ast.Name)
                    and argumento.value.id == "models"
                ):
                    nomes.append(argumento.attr)

        if "Profissional" in nomes:
            consultas.append(node)

    return consultas


def chamadas_com_bloqueio(funcao):
    chamadas = []

    for node in ast.walk(funcao):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "with_for_update"
        ):
            chamadas.append(node)

    return chamadas


def test_exclusao_solicita_bloqueio_do_profissional():
    funcao = obter_funcao(
        "profissional_service.py",
        "deletar_profissional",
    )

    consultas = consultas_profissional(funcao)
    bloqueios = chamadas_com_bloqueio(funcao)

    assert consultas, "Consulta do profissional nao encontrada."

    assert bloqueios, (
        "A exclusao precisa usar with_for_update() "
        "antes de verificar reservas ativas."
    )

    assert min(node.lineno for node in bloqueios) < min(
        node.lineno
        for node in ast.walk(funcao)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "delete"
    ), "O bloqueio deve ocorrer antes da exclusao."


def test_agendamento_solicita_bloqueio_do_profissional():
    funcao = obter_funcao(
        "agendamento_service.py",
        "criar_novo_agendamento",
    )

    consultas = consultas_profissional(funcao)
    bloqueios = chamadas_com_bloqueio(funcao)

    assert consultas, "Consulta do profissional nao encontrada."

    assert bloqueios, (
        "O agendamento precisa usar with_for_update() "
        "antes de consultar disponibilidade e gravar."
    )

    assert min(node.lineno for node in bloqueios) > min(
        node.lineno for node in consultas
    ), "Bloqueio fora da sequencia esperada."


def test_ambas_as_operacoes_possuem_commit():
    exclusao = obter_funcao(
        "profissional_service.py",
        "deletar_profissional",
    )

    cadastro = obter_funcao(
        "agendamento_service.py",
        "criar_novo_agendamento",
    )

    for funcao in (exclusao, cadastro):
        commits = [
            node
            for node in ast.walk(funcao)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "commit"
        ]

        assert commits, (
            f"{funcao.name} precisa finalizar a transacao."
        )
