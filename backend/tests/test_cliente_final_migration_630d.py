
from pathlib import Path
import ast

import pytest


ARQUIVO = (
    Path(__file__).resolve().parents[1]
    / "cliente_final_migration_alembic_rascunho_630d.py"
)


def carregar():
    codigo = ARQUIVO.read_text(encoding="ascii")
    return ast.parse(codigo)


def funcoes():
    return {
        node.name: node
        for node in carregar().body
        if isinstance(node, ast.FunctionDef)
    }


def comandos_upgrade():
    funcao = funcoes()["upgrade"]

    comandos = []

    for instrucao in funcao.body:
        assert isinstance(instrucao, ast.Expr)

        chamada = instrucao.value

        assert isinstance(chamada, ast.Call)
        assert isinstance(chamada.func, ast.Attribute)
        assert chamada.func.attr == "execute"

        assert len(chamada.args) == 1

        comandos.append(
            ast.literal_eval(chamada.args[0])
        )

    return comandos


def test_630d_revisao_e_dependencia():
    arvore = carregar()

    dados = {}

    for node in arvore.body:
        if isinstance(node, ast.Assign):
            for alvo in node.targets:
                if isinstance(alvo, ast.Name):
                    dados[alvo.id] = ast.literal_eval(
                        node.value
                    )

    assert dados["revision"] == "cfdoc630d26"
    assert dados["down_revision"] == "c529vinculo26a"


def test_630d_tabelas_e_indices():
    comandos = comandos_upgrade()

    assert len(comandos) == 10

    assert sum(
        c.upper().startswith("CREATE TABLE ")
        for c in comandos
    ) == 3

    assert sum(
        c.upper().startswith("CREATE INDEX ")
        for c in comandos
    ) == 5


def test_630d_trigger_apos_criacao_das_tabelas():
    comandos = comandos_upgrade()

    assert "CREATE OR REPLACE FUNCTION" in (
        comandos[8].upper()
    )

    assert "CREATE TRIGGER" in comandos[9].upper()

    assert "BEFORE UPDATE OR DELETE" in (
        comandos[9].upper()
    )

    assert "RAISE EXCEPTION" in comandos[8].upper()


def test_630d_downgrade_nao_apaga_dados():
    funcao = funcoes()["downgrade"]

    assert len(funcao.body) == 1
    assert isinstance(funcao.body[0], ast.Raise)

    codigo = ARQUIVO.read_text(encoding="ascii")

    assert "NAO EXECUTAR EM BANCO" in codigo
    assert "migrations/versions" in codigo

    # Nao ha instrucoes destrutivas no downgrade.
    assert "op.drop_table(" not in codigo
    assert "op.drop_index(" not in codigo
