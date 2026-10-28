import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


def recuperar():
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


def chamadas(ramo, nome):
    return [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Call)
        and ast.unparse(no.func) == nome
    ]


def releitura_evento(ramo):
    atribuicoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Assign)
        and any(
            isinstance(alvo, ast.Name)
            and alvo.id == "anterior"
            for alvo in no.targets
        )
        and any(
            isinstance(chamada, ast.Call)
            and ast.unparse(chamada.func) == "db.query"
            and chamada.args
            and ast.unparse(chamada.args[0])
            == "models.EventoStripeRecebido"
            for chamada in ast.walk(no.value)
        )
    ]

    assert len(atribuicoes) == 1, (
        "A recuperacao deve reler exatamente "
        "um registro de idempotencia."
    )

    return atribuicoes[0]


def test_stripe_antes_dos_bloqueios():
    ramo = recuperar()

    externa = chamadas(
        ramo, "obter_assinatura_stripe_validada"
    )
    empresa = chamadas(
        ramo, "bloquear_barbearia_stripe"
    )
    releitura = releitura_evento(ramo)

    assert len(externa) == 1
    assert len(empresa) == 1

    assert (
        externa[0].lineno
        < empresa[0].lineno
        < releitura.lineno
    )


def test_releitura_evento_usa_for_update():
    ramo = recuperar()
    releitura = releitura_evento(ramo)

    bloqueios = [
        no for no in ast.walk(releitura.value)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "with_for_update"
    ]

    assert len(bloqueios) == 1, (
        "O registro de idempotencia deve ser "
        "bloqueado durante a transicao de status."
    )


def test_releitura_atualiza_identidade_sqlalchemy():
    ramo = recuperar()
    releitura = releitura_evento(ramo)

    atualizacoes = [
        no for no in ast.walk(releitura.value)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "populate_existing"
    ]

    assert len(atualizacoes) == 1, (
        "A releitura precisa atualizar o objeto "
        "que pode estar no mapa de identidade."
    )


def test_evento_validado_antes_do_commit():
    ramo = recuperar()
    releitura = releitura_evento(ramo)

    validacoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.If)
        and no.lineno > releitura.lineno
        and "anterior.status != 'adiado'"
        in ast.unparse(no.test)
    ]

    finalizacoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Assign)
        and any(
            ast.unparse(alvo) == "anterior.status"
            for alvo in no.targets
        )
        and isinstance(no.value, ast.Constant)
        and no.value.value == "processado"
    ]

    commits = chamadas(ramo, "db.commit")

    assert len(validacoes) == 1
    assert len(finalizacoes) == 1
    assert len(commits) == 1

    assert (
        releitura.lineno
        < validacoes[0].lineno
        < finalizacoes[0].lineno
        < commits[0].lineno
    )
