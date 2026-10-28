import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


def obter_condicao_checkout():
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.AsyncFunctionDef)
        and no.name == "webhook_stripe"
    ]
    assert len(funcoes) == 1

    checkout = [
        no for no in ast.walk(funcoes[0])
        if isinstance(no, ast.If)
        and ast.unparse(no.test)
        == "tipo_evento == 'checkout.session.completed'"
    ]
    assert len(checkout) == 1

    # Localiza os dois blocos que atribuem "ativa".
    confirmacoes = []
    for no in ast.walk(checkout[0]):
        if not isinstance(no, ast.If):
            continue

        if any(
            isinstance(item, ast.Assign)
            and isinstance(item.value, ast.Constant)
            and item.value.value == "ativa"
            and any(
                isinstance(alvo, ast.Attribute)
                and isinstance(alvo.value, ast.Name)
                and alvo.value.id == "barbearia"
                and alvo.attr == "status_assinatura"
                for alvo in item.targets
            )
            for item in no.body
        ):
            confirmacoes.append(no)

    assert len(confirmacoes) == 2, (
        "Esperados os dois caminhos de confirmacao do checkout."
    )

    return confirmacoes, checkout[0]


def test_condicao_de_confirmacao_esta_localizada():
    confirmacoes, checkout = obter_condicao_checkout()

    assert len(confirmacoes) == 2

    for ramo in confirmacoes:
        assert isinstance(ramo.test, ast.expr)
        assert ast.unparse(ramo.test) in {
            "payment_status == 'paid'",
            "status_atual_stripe == 'active'",
        }

    assert {
        ast.unparse(ramo.test)
        for ramo in confirmacoes
    } == {
        "payment_status == 'paid'",
        "status_atual_stripe == 'active'",
    }


def test_subscription_id_nao_comprova_pagamento():
    confirmacoes, checkout = obter_condicao_checkout()

    # No caminho legado a propria condicao deve
    # exigir explicitamente checkout pago.
    legado = [
        no for no in confirmacoes
        if ast.unparse(no.test)
        == "payment_status == 'paid'"
    ]
    assert len(legado) == 1

    # Na reconciliacao, status active sozinho nao basta.
    reconciliado = [
        no for no in confirmacoes
        if ast.unparse(no.test)
        == "status_atual_stripe == 'active'"
    ]
    assert len(reconciliado) == 1

    pagamentos = [
        no for no in reconciliado[0].body
        if isinstance(no, ast.If)
        and ast.unparse(no.test)
        == "payment_status == 'paid'"
    ]

    assert len(pagamentos) == 1, (
        "Assinatura Stripe active nao comprova pagamento "
        "sem checkout payment_status paid."
    )

    bloco_pago = pagamentos[0].body

    assert any(
        isinstance(no, ast.Assign)
        and isinstance(no.value, ast.Constant)
        and no.value.value is True
        and any(
            isinstance(alvo, ast.Attribute)
            and isinstance(alvo.value, ast.Name)
            and alvo.value.id == "barbearia"
            and alvo.attr == "plano_ativo"
            for alvo in no.targets
        )
        for no in bloco_pago
    )

    assert not any(
        isinstance(no, ast.Assign)
        and isinstance(no.value, ast.Constant)
        and no.value.value is True
        and any(
            isinstance(alvo, ast.Attribute)
            and alvo.attr == "plano_ativo"
            for alvo in no.targets
        )
        for no in pagamentos[0].orelse
    )
