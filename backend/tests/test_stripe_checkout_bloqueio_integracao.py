import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


def checkout():
    arvore = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig"),
        filename=str(ROUTER),
    )
    webhook = [
        no for no in arvore.body
        if isinstance(no, ast.AsyncFunctionDef)
        and no.name == "webhook_stripe"
    ]
    assert len(webhook) == 1

    ramos = [
        no for no in ast.walk(webhook[0])
        if isinstance(no, ast.If)
        and ast.unparse(no.test)
        == "tipo_evento == 'checkout.session.completed'"
    ]
    assert len(ramos) == 1
    return ramos[0]


def bloqueios(ramo):
    return [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "bloquear_barbearia_stripe"
    ]


def test_checkout_usa_bloqueio_por_empresa():
    ramo = checkout()
    chamadas = bloqueios(ramo)

    assert len(chamadas) == 1, (
        "Checkout deve adquirir FOR UPDATE "
        "atraves do helper transacional."
    )

    chamada = chamadas[0]
    assert len(chamada.args) == 2
    assert ast.unparse(chamada.args[0]) == "db"
    assert ast.unparse(chamada.args[1]) == "barbearia_id"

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
        "Checkout nao deve consultar Barbearia "
        "diretamente sem bloqueio."
    )


def test_checkout_bloqueia_antes_de_ler_estado():
    ramo = checkout()
    chamadas = bloqueios(ramo)
    assert len(chamadas) == 1

    linha_bloqueio = chamadas[0].lineno

    atributos = {
        "status_assinatura",
        "status_pagamento",
        "stripe_checkout_session_id",
        "stripe_subscription_id",
        "stripe_customer_id",
        "plano_ativo",
    }

    acessos = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Attribute)
        and isinstance(no.value, ast.Name)
        and no.value.id == "barbearia"
        and no.attr in atributos
    ]

    assert acessos
    assert all(
        no.lineno > linha_bloqueio
        for no in acessos
    ), (
        "Estado comercial acessado antes "
        "do bloqueio da empresa."
    )


def test_checkout_preserva_guardas_de_seguranca():
    ramo = checkout()
    fonte = ast.unparse(ramo)

    # Contrato de preservacao das protecoes atuais.
    assert "status_assinatura_atual == 'desativada'" in fonte
    assert "sessao_recebida != sessao_esperada" in fonte
    assert "checkout_mesma_assinatura" in fonte
    assert "estados_preservados" in fonte
    assert "obter_assinatura_stripe_validada" in fonte

    assert "capturar_estado_assinatura" in fonte
    assert "registrar_evento_ciclo_vida_assinatura" in fonte
