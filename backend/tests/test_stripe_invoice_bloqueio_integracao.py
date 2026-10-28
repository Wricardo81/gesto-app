import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


def obter_funcao():
    arvore = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig"),
        filename=str(ROUTER),
    )
    candidatas = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "atualizar_barbearia_por_invoice"
    ]
    assert len(candidatas) == 1
    return candidatas[0]


def obter_bloqueios(funcao):
    return [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "bloquear_barbearia_stripe"
    ]


def test_invoice_consulta_empresa_com_bloqueio():
    funcao = obter_funcao()
    bloqueios = obter_bloqueios(funcao)

    assert len(bloqueios) == 1, (
        "Invoice deve bloquear a empresa identificada."
    )

    chamada = bloqueios[0]
    assert len(chamada.args) == 2
    assert ast.unparse(chamada.args[0]) == "db"

    # O invoice chega com subscription_id, nao com
    # o ID interno da empresa. A busca inicial e valida.
    consultas = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
        and no.func.attr == "query"
        and no.args
        and ast.unparse(no.args[0]) == "models.Barbearia"
    ]

    assert len(consultas) == 1
    assert consultas[0].lineno < chamada.lineno

    assert any(
        "stripe_subscription_id" in ast.unparse(no)
        and "subscription_id" in ast.unparse(no)
        for no in ast.walk(funcao)
        if isinstance(no, ast.Compare)
        and no.lineno < chamada.lineno
    ), "Busca inicial deve usar subscription_id."

    # Depois da busca, o bloqueio deve usar a PK interna.
    assert "barbearia.id" in ast.unparse(chamada.args[1])


def test_invoice_bloqueia_antes_do_estado_financeiro():
    funcao = obter_funcao()
    bloqueios = obter_bloqueios(funcao)

    assert len(bloqueios) == 1
    linha_bloqueio = bloqueios[0].lineno

    # O registro retornado sob FOR UPDATE precisa
    # voltar a ser a referencia usada pelo processamento.
    atribuicoes_bloqueadas = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Name)
            and alvo.id == "barbearia"
            for alvo in no.targets
        )
        and any(
            chamada is bloqueios[0]
            for chamada in ast.walk(no.value)
        )
    ]

    assert len(atribuicoes_bloqueadas) == 1

    # Uma recontratacao concorrente pode trocar
    # o vinculo entre a busca inicial e FOR UPDATE.
    verificacoes = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.If)
        and no.lineno > linha_bloqueio
        and "barbearia.stripe_subscription_id"
        in ast.unparse(no.test)
        and "subscription_id" in ast.unparse(no.test)
        and any(
            isinstance(item, ast.Return)
            for item in no.body
        )
    ]

    assert len(verificacoes) >= 1, (
        "Invoice deve rejeitar vinculo divergente "
        "depois de adquirir FOR UPDATE."
    )

    linha_validacao = min(
        no.lineno for no in verificacoes
    )

    acessos_financeiros = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Attribute)
        and isinstance(no.value, ast.Name)
        and no.value.id == "barbearia"
        and no.attr in {
            "status_pagamento",
            "status_assinatura",
            "ultima_cobranca_status",
            "ultimo_pagamento_em",
            "plano_ativo",
        }
    ]

    assert acessos_financeiros

    assert all(
        linha_validacao < no.lineno
        for no in acessos_financeiros
    ), (
        "Leitura ou escrita financeira antes "
        "da revalidacao da assinatura."
    )


def test_invoice_preserva_commit_controlado():
    funcao = obter_funcao()
    argumentos = [
        argumento.arg
        for argumento in funcao.args.args
    ]
    assert "commit" in argumentos

    commits = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
        and no.func.attr == "commit"
    ]

    assert len(commits) == 1

    condicionais = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.If)
        and isinstance(no.test, ast.Name)
        and no.test.id == "commit"
    ]

    assert len(condicionais) == 1
    assert any(
        commit in list(ast.walk(condicionais[0]))
        for commit in commits
    )
