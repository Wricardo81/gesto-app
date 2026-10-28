from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]

ROUTER = (
    ROOT
    / "backend"
    / "routers"
    / "assinatura_stripe_router.py"
).read_text(
    encoding="utf-8"
)


def bloco_checkout():
    inicio = ROUTER.find(
        '    if tipo_evento == "checkout.session.completed":'
    )

    assert inicio >= 0

    fim = ROUTER.find(
        "\n    return {",
        inicio,
    )

    assert fim > inicio

    return ROUTER[inicio:fim]


def test_checkout_captura_estado_anterior():
    bloco = bloco_checkout()

    assert (
        "estado_anterior_checkout"
        in bloco
    )

    assert (
        "capturar_estado_assinatura("
        in bloco
    )


def test_checkout_registra_evento():
    bloco = bloco_checkout()

    assert (
        "registrar_evento_ciclo_vida_assinatura("
        in bloco
    )

    assert (
        'tipo_evento="checkout.session.completed"'
        in bloco
    )

    assert (
        'origem="stripe_checkout"'
        in bloco
    )


def test_checkout_evento_antes_commit():
    import ast

    codigo = ROUTER
    arvore = ast.parse(codigo)

    webhooks = [
        no for no in arvore.body
        if isinstance(no, ast.AsyncFunctionDef)
        and no.name == "webhook_stripe"
    ]
    assert len(webhooks) == 1

    webhook = webhooks[0]

    ramos_checkout = [
        no for no in ast.walk(webhook)
        if isinstance(no, ast.If)
        and ast.unparse(no.test)
        == "tipo_evento == 'checkout.session.completed'"
    ]
    assert len(ramos_checkout) == 1

    registros_historico = [
        no for no in ast.walk(ramos_checkout[0])
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "registrar_evento_ciclo_vida_assinatura"
    ]
    assert len(registros_historico) == 1

    # O commit principal deve estar diretamente no bloco try
    # que engloba os ramos financeiros, nao dentro do checkout.
    blocos_try = [
        no for no in ast.walk(webhook)
        if isinstance(no, ast.Try)
        and ramos_checkout[0] in no.body
    ]
    assert len(blocos_try) == 1

    bloco = blocos_try[0]

    commits_normais = [
        no for no in bloco.body
        if isinstance(no, ast.Expr)
        and isinstance(no.value, ast.Call)
        and ast.unparse(no.value.func) == "db.commit"
    ]
    assert len(commits_normais) == 1
    commit_normal = commits_normais[0]

    # Conclusao do registro idempotente antes do commit.
    conclusoes = [
        no for no in bloco.body
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Attribute)
            and isinstance(alvo.value, ast.Name)
            and alvo.value.id == "registro"
            and alvo.attr == "status"
            for alvo in no.targets
        )
        and isinstance(no.value, ast.Constant)
        and no.value.value == "processado"
    ]
    assert len(conclusoes) == 1

    assert (
        registros_historico[0].lineno
        < conclusoes[0].lineno
        < commit_normal.lineno
    )

    # O commit antecipado somente e permitido no caminho
    # de empresa desativada, marcado como ignorado.
    ramos_desativados = [
        no for no in ast.walk(ramos_checkout[0])
        if isinstance(no, ast.If)
        and ast.unparse(no.test)
        == "status_assinatura_atual == 'desativada'"
    ]
    assert len(ramos_desativados) == 1

    ramo_desativado = ramos_desativados[0]
    assert any(
        isinstance(no, ast.Assign)
        and isinstance(no.value, ast.Constant)
        and no.value.value == "ignorado"
        for no in ramo_desativado.body
    )
    assert any(
        isinstance(no, ast.Call)
        and ast.unparse(no.func) == "db.commit"
        for instrucao in ramo_desativado.body
        for no in ast.walk(instrucao)
    )


def test_checkout_preserva_estados_atuais():
    bloco = bloco_checkout()

    assert (
        'barbearia.status_pagamento = "em_dia"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = "ativa"'
        in bloco
    )

    assert (
        "barbearia.plano_ativo = True"
        in bloco
    )

    assert (
        'barbearia.status_pagamento = "pendente"'
        in bloco
    )

    assert (
        'barbearia.status_assinatura = "checkout_concluido"'
        in bloco
    )

    assert (
        "barbearia.plano_ativo = False"
        in bloco
    )


def test_checkout_preserva_protecao_empresa_desativada():
    bloco = bloco_checkout()

    assert (
        'status_assinatura_atual == "desativada"'
        in bloco
    )
