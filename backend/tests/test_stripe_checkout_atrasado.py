import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


def obter_checkout():
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo)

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
        == "tipo_evento == 'checkout.session.completed'"
    ]
    assert len(ramos) == 1

    return ramos[0]


def obter_ramo_pagamento():
    checkout = obter_checkout()

    ramos = [
        no for no in ast.walk(checkout)
        if isinstance(no, ast.If)
        and ast.unparse(no.test)
        == "payment_status == 'paid'"
    ]

    # Checkout reconciliado e checkout legado.
    assert len(ramos) == 2

    return ramos


def status_protegidos():
    checkout = obter_checkout()

    # Exige que o conjunto de estados seja declarado
    # dentro do processamento do checkout.
    declaracoes = [
        no for no in ast.walk(checkout)
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Name)
            and alvo.id == "estados_preservados"
            for alvo in no.targets
        )
    ]
    assert len(declaracoes) == 1

    declaracao = declaracoes[0]
    assert isinstance(declaracao.value, ast.Set)

    estados = {
        ast.literal_eval(elemento)
        for elemento in declaracao.value.elts
    }

    # A protecao exige a mesma subscription_id,
    # alem da pertinencia ao conjunto.
    guardas = [
        no for no in ast.walk(checkout)
        if isinstance(no, ast.If)
        and "checkout_mesma_assinatura"
            in ast.unparse(no.test)
        and "status_assinatura_atual"
            in ast.unparse(no.test)
        and "estados_preservados"
            in ast.unparse(no.test)
    ]
    assert len(guardas) == 1

    guarda = guardas[0]

    # A verificacao deve marcar o evento como ignorado
    # e sair antes de alterar o estado financeiro.
    assert any(
        isinstance(no, ast.Assign)
        and isinstance(no.value, ast.Constant)
        and no.value.value == "ignorado"
        and any(
            isinstance(alvo, ast.Attribute)
            and alvo.attr == "status"
            and isinstance(alvo.value, ast.Name)
            and alvo.value.id == "registro"
            for alvo in no.targets
        )
        for no in guarda.body
    )

    assert any(
        isinstance(no, ast.Return)
        for no in guarda.body
    )

    alteracoes_status = [
        no for no in ast.walk(checkout)
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Attribute)
            and alvo.attr == "status_assinatura"
            and isinstance(alvo.value, ast.Name)
            and alvo.value.id == "barbearia"
            for alvo in no.targets
        )
    ]

    assert alteracoes_status
    assert guarda.lineno < min(
        no.lineno for no in alteracoes_status
    )

    return estados


def test_checkout_pendente_protege_assinatura_ativa():
    verificacoes = status_protegidos()

    assert "active" in verificacoes and "ativa" in verificacoes, (
        "Checkout pendente pode sobrescrever uma assinatura "
        "ativa sem verificar o estado anterior."
    )


def test_checkout_pago_protege_cancelamento_efetivado():
    verificacoes = status_protegidos()

    assert "canceled" in verificacoes and "cancelada" in verificacoes, (
        "Checkout atrasado pode reativar assinatura "
        "cancelada sem verificar o estado anterior."
    )


def test_checkout_ainda_exige_pagamento_paid():
    ramos = obter_ramo_pagamento()

    assert len(ramos) == 2

    for ramo in ramos:
        assert ast.unparse(ramo.test) == (
            "payment_status == 'paid'"
        )

        # Ambos os caminhos possuem confirmacao
        # explicita do estado financeiro.
        atribuicoes = [
            no
            for no in ast.walk(ramo)
            if isinstance(no, ast.Assign)
            and any(
                isinstance(alvo, ast.Attribute)
                and alvo.attr == "status_pagamento"
                and isinstance(alvo.value, ast.Name)
                and alvo.value.id == "barbearia"
                for alvo in no.targets
            )
        ]

        assert any(
            isinstance(no.value, ast.Constant)
            and no.value.value == "em_dia"
            for no in atribuicoes
        )
