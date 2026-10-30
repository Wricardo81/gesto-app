"""
Contrato de privacidade da consulta publica de agendamentos.

Uma consulta que apresenta somente o telefone nao deve
revelar historico ou codigos publicos sem autorizacao.
"""

import ast
from pathlib import Path


def test_listagem_publica_exige_autorizacao_verificavel():
    """Regressao: telefone isolado nao comprova identidade."""

    arquivo = (
        Path(__file__).resolve().parents[1]
        / "routers/agendamento_router.py"
    )

    arvore = ast.parse(
        arquivo.read_text(encoding="utf-8-sig")
    )

    funcao = next(
        (
            item
            for item in arvore.body
            if isinstance(
                item, (ast.FunctionDef, ast.AsyncFunctionDef)
            )
            and item.name
            == "listar_agendamentos_cliente_publico"
        ),
        None,
    )

    assert funcao is not None, (
        "Endpoint de listagem publica nao encontrado."
    )

    argumentos = {
        argumento.arg
        for argumento in (
            funcao.args.posonlyargs
            + funcao.args.args
            + funcao.args.kwonlyargs
        )
    }

    # Este teste estabelece uma primeira barreira
    # estrutural, nao uma auditoria completa do fluxo.
    #
    # O contrato definitivo devera testar tambem:
    # - autorizacao valida vinculada ao tenant;
    # - telefone correspondente ao token;
    # - expiracao e revogacao;
    # - rejeicao de acessos sem autorizacao;
    # - ausencia de codigos publicos em respostas negadas.

    assert (
        "autorizacao_cliente" in argumentos
    ), (
        "FALHA DE PRIVACIDADE: a listagem publica "
        "ainda nao declara a dependencia "
        "'autorizacao_cliente'. Telefone isolado "
        "nao comprova identidade."
    )
