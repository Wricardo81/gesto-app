import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


def recuperar_ramo():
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


def test_adiado_extrai_customer_do_evento():
    ramo = recuperar_ramo()

    atribuicoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Name)
            and alvo.id == "cliente_evento_adiado"
            for alvo in no.targets
        )
    ]

    assert len(atribuicoes) == 1, (
        "Recuperacao deve extrair e normalizar "
        "o customer recebido no evento Stripe."
    )

    expressao = ast.unparse(atribuicoes[0].value)

    assert "objeto.get('customer')" in expressao


def test_adiado_confere_customer_apos_bloqueio():
    ramo = recuperar_ramo()

    bloqueios = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "bloquear_barbearia_stripe"
    ]

    assert len(bloqueios) == 1

    validacoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.If)
        and no.lineno > bloqueios[0].lineno
        and "cliente_evento_adiado" in ast.unparse(no.test)
        and "cliente_atual" in ast.unparse(no.test)
        and isinstance(no.test, ast.BoolOp)
        and isinstance(no.test.op, ast.And)
    ]

    assert validacoes, (
        "Autorizacao final deve comparar cliente "
        "do evento com cliente atual da empresa."
    )

    assert any(
        "cliente_evento_adiado == cliente_atual"
        in ast.unparse(no.test)
        for no in validacoes
    ), (
        "Customer divergente nao pode autorizar "
        "a finalizacao do evento adiado."
    )


def test_adiado_preserva_validacao_e_commit():
    ramo = recuperar_ramo()

    fonte = ast.unparse(ramo)

    assert "assinatura_atual == assinatura_adiada" in fonte
    assert "sessao_autorizada" in fonte
    assert "estado_atual" in fonte

    chamadas = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
    ]

    externas = [
        no for no in chamadas
        if ast.unparse(no.func)
        == "obter_assinatura_stripe_validada"
    ]

    commits = [
        no for no in chamadas
        if ast.unparse(no.func) == "db.commit"
    ]

    finais = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Assign)
        and any(
            ast.unparse(alvo) == "anterior.status"
            for alvo in no.targets
        )
        and isinstance(no.value, ast.Constant)
        and no.value.value == "processado"
    ]

    assert len(externas) == 1
    assert len(commits) == 1
    assert len(finais) == 1

    assert (
        externas[0].lineno
        < finais[0].lineno
        < commits[0].lineno
    )
