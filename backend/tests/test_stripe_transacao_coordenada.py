import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


def ler_funcoes():
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    nomes = {
        "atualizar_barbearia_por_assinatura",
        "atualizar_barbearia_por_invoice",
        "webhook_stripe",
    }

    encontradas = {
        no.name: no
        for no in arvore.body
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef))
        and no.name in nomes
    }

    assert set(encontradas) == nomes
    return encontradas


def obter_parametro_commit(funcao):
    parametros = funcao.args.args
    defaults = funcao.args.defaults

    valores_padrao = dict(
        zip(
            [arg.arg for arg in parametros[-len(defaults):]]
            if defaults else [],
            defaults,
        )
    )

    assert "commit" in [arg.arg for arg in parametros], (
        f"{funcao.name} precisa aceitar commit opcional."
    )

    assert "commit" in valores_padrao, (
        f"{funcao.name} precisa preservar chamadas diretas."
    )

    assert ast.literal_eval(valores_padrao["commit"]) is True

    return True


def verificar_commit_condicional(funcao):
    commits = [
        no
        for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "commit"
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
    ]

    assert len(commits) == 1, (
        f"{funcao.name}: esperado um db.commit."
    )

    condicoes = [
        no
        for no in ast.walk(funcao)
        if isinstance(no, ast.If)
        and isinstance(no.test, ast.Name)
        and no.test.id == "commit"
    ]

    assert len(condicoes) == 1, (
        f"{funcao.name}: db.commit deve ser condicional."
    )

    ramo = condicoes[0]

    assert any(
        isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "commit"
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
        for instrucao in ramo.body
        for no in ast.walk(instrucao)
    ), (
        f"{funcao.name}: db.commit fora do ramo commit."
    )


def verificar_chamada_sem_commit(webhook, nome):
    chamadas = [
        no
        for no in ast.walk(webhook)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == nome
    ]

    assert len(chamadas) == 1, (
        f"Webhook deve chamar {nome} uma vez."
    )

    argumentos = {
        item.arg: item.value
        for item in chamadas[0].keywords
    }

    assert "commit" in argumentos, (
        f"Webhook precisa passar commit=False para {nome}."
    )

    assert ast.literal_eval(argumentos["commit"]) is False


def test_assinatura_aceita_commit_opcional():
    funcoes = ler_funcoes()
    assert obter_parametro_commit(
        funcoes["atualizar_barbearia_por_assinatura"]
    )


def test_invoice_aceita_commit_opcional():
    funcoes = ler_funcoes()
    assert obter_parametro_commit(
        funcoes["atualizar_barbearia_por_invoice"]
    )


def test_assinatura_nao_precisa_confirmar_sozinha():
    funcoes = ler_funcoes()
    verificar_commit_condicional(
        funcoes["atualizar_barbearia_por_assinatura"]
    )


def test_invoice_nao_precisa_confirmar_sozinha():
    funcoes = ler_funcoes()
    verificar_commit_condicional(
        funcoes["atualizar_barbearia_por_invoice"]
    )


def test_webhook_coordena_assinatura_sem_commit_interno():
    funcoes = ler_funcoes()
    verificar_chamada_sem_commit(
        funcoes["webhook_stripe"],
        "atualizar_barbearia_por_assinatura",
    )


def test_webhook_coordena_invoice_sem_commit_interno():
    funcoes = ler_funcoes()
    verificar_chamada_sem_commit(
        funcoes["webhook_stripe"],
        "atualizar_barbearia_por_invoice",
    )
