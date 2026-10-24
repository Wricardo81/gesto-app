"""Regressao da referencia ao profissional nos agendamentos.

Os testes verificam o contrato de persistencia do
servico e a compatibilidade do modelo historico.
"""

import ast
from pathlib import Path

import models


BASE = Path(__file__).resolve().parents[1]


def _funcao_criacao():
    arquivo = BASE / "services/agendamento_service.py"
    arvore = ast.parse(
        arquivo.read_text(encoding="utf-8-sig")
    )

    funcoes = [
        node
        for node in arvore.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "criar_novo_agendamento"
    ]

    assert len(funcoes) == 1

    return funcoes[0]


def _construtor_agendamento():
    funcao = _funcao_criacao()

    construtores = [
        node
        for node in ast.walk(funcao)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "models"
        and node.func.attr == "Agendamento"
    ]

    assert len(construtores) == 1

    return construtores[0]


def _argumentos():
    construtor = _construtor_agendamento()

    return {
        item.arg: item.value
        for item in construtor.keywords
        if item.arg is not None
    }


def test_modelo_mantem_nome_historico_e_id_opcional():
    tabela = models.Agendamento.__table__

    assert "profissional" in tabela.c
    assert "profissional_id" in tabela.c
    assert tabela.c.profissional_id.nullable is True

    fk = list(tabela.c.profissional_id.foreign_keys)

    assert len(fk) == 1
    assert fk[0].target_fullname == "profissionais.id"
    assert fk[0].ondelete == "SET NULL"


def test_criacao_persiste_nome_historico():
    argumentos = _argumentos()

    assert "profissional" in argumentos

    valor = argumentos["profissional"]

    assert isinstance(valor, ast.Attribute)
    assert isinstance(valor.value, ast.Name)
    assert valor.value.id == "profissional"
    assert valor.attr == "nome"


def test_criacao_persiste_id_do_profissional_validado():
    argumentos = _argumentos()

    assert "profissional_id" in argumentos, (
        "Novo agendamento deve persistir profissional_id."
    )

    valor = argumentos["profissional_id"]

    assert isinstance(valor, ast.Attribute), (
        "O ID deve vir do profissional validado."
    )

    assert isinstance(valor.value, ast.Name)
    assert valor.value.id == "profissional"
    assert valor.attr == "id"


def test_consulta_profissional_restringe_tenant():
    funcao = _funcao_criacao()

    filtros = [
        node
        for node in ast.walk(funcao)
        if isinstance(node, ast.Attribute)
        and node.attr == "barbearia_slug"
        and isinstance(node.value, ast.Attribute)
        and node.value.attr == "Profissional"
        and isinstance(node.value.value, ast.Name)
        and node.value.value.id == "models"
    ]

    assert filtros, (
        "Consulta do profissional precisa restringir tenant."
    )
