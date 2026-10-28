import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


def obter_ramo_adiado():
    arvore = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig"),
        filename=str(ROUTER),
    )

    webhooks = [
        no for no in arvore.body
        if isinstance(no, ast.AsyncFunctionDef)
        and no.name == "webhook_stripe"
    ]

    assert len(webhooks) == 1

    ramos = [
        no for no in ast.walk(webhooks[0])
        if isinstance(no, ast.If)
        and ast.unparse(no.test)
        == "anterior and anterior.status == 'adiado'"
    ]

    assert len(ramos) == 1
    return ramos[0]


def obter_bloqueios(ramo):
    return [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "bloquear_barbearia_stripe"
    ]


def test_evento_adiado_adquire_bloqueio_da_empresa():
    ramo = obter_ramo_adiado()
    bloqueios = obter_bloqueios(ramo)

    assert len(bloqueios) == 1, (
        "Recuperacao de evento adiado deve adquirir "
        "bloqueio transacional por empresa."
    )

    chamada = bloqueios[0]

    assert len(chamada.args) == 2
    assert ast.unparse(chamada.args[0]) == "db"

    argumento = ast.unparse(chamada.args[1])

    assert "empresa_id_adiada" in argumento, (
        "Bloqueio deve usar o ID interno da empresa."
    )

    consultas_diretas = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "query"
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
        and no.args
        and ast.unparse(no.args[0]) == "models.Barbearia"
    ]

    assert not consultas_diretas, (
        "Recuperacao nao deve consultar a empresa "
        "diretamente sem FOR UPDATE."
    )


def test_adiado_bloqueia_antes_de_ler_estado_comercial():
    ramo = obter_ramo_adiado()
    bloqueios = obter_bloqueios(ramo)

    assert len(bloqueios) == 1

    linha_bloqueio = bloqueios[0].lineno

    campos_comerciais = {
        "stripe_subscription_id",
        "stripe_customer_id",
        "stripe_checkout_session_id",
        "status_assinatura",
        "status_pagamento",
        "plano_ativo",
    }

    acessos = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Attribute)
        and isinstance(no.value, ast.Name)
        and no.value.id == "empresa_adiada"
        and no.attr in campos_comerciais
    ]

    assert acessos, (
        "Leituras comerciais do evento adiado ausentes."
    )

    assert all(
        acesso.lineno > linha_bloqueio
        for acesso in acessos
    ), (
        "Estado comercial acessado antes "
        "do bloqueio transacional."
    )

    atribuicoes_empresa = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Name)
            and alvo.id == "empresa_adiada"
            for alvo in no.targets
        )
        and any(
            chamada is bloqueios[0]
            for chamada in ast.walk(no.value)
        )
    ]

    assert len(atribuicoes_empresa) == 1, (
        "O objeto comercial deve vir da consulta bloqueada."
    )


def test_adiado_valida_stripe_antes_de_finalizar():
    ramo = obter_ramo_adiado()

    validacoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "obter_assinatura_stripe_validada"
    ]

    assert len(validacoes) == 1

    finalizacoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Attribute)
            and ast.unparse(alvo) == "anterior.status"
            for alvo in no.targets
        )
        and isinstance(no.value, ast.Constant)
        and no.value.value == "processado"
    ]

    assert len(finalizacoes) == 1

    commits = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
        and no.func.attr == "commit"
    ]

    assert len(commits) == 1

    assert (
        validacoes[0].lineno
        < finalizacoes[0].lineno
        < commits[0].lineno
    ), (
        "A recuperacao deve validar a assinatura "
        "antes de processar e confirmar o evento."
    )
