import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


def ramo_adiado():
    arvore = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig")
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


def test_consulta_stripe_antecede_bloqueio_empresa():
    ramo = ramo_adiado()

    externas = chamadas(
        ramo, "obter_assinatura_stripe_validada"
    )
    bloqueios = chamadas(
        ramo, "bloquear_barbearia_stripe"
    )

    assert len(externas) == 1
    assert len(bloqueios) == 1

    assert externas[0].lineno < bloqueios[0].lineno, (
        "A consulta externa Stripe nao deve ocorrer "
        "com FOR UPDATE da empresa ja adquirido."
    )


def test_revalidacao_comercial_apos_bloqueio():
    ramo = ramo_adiado()
    bloqueios = chamadas(
        ramo, "bloquear_barbearia_stripe"
    )

    assert len(bloqueios) == 1
    linha_bloqueio = bloqueios[0].lineno

    # Exigimos que a decisao final de autorizacao
    # seja posterior ao bloqueio e confira os vinculos
    # atuais, nao somente uma fotografia anterior.
    verificacoes = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.If)
        and no.lineno > linha_bloqueio
        and all(
            token in ast.unparse(no.test)
            for token in (
                "assinatura_atual",
                "assinatura_adiada",
                "cliente_atual",
                "sessao_autorizada",
                "estado_atual",
            )
        )
    ]

    assert len(verificacoes) >= 1

    # Os valores usados na decisao precisam ser
    # lidos novamente da empresa bloqueada.
    campos = {
        "stripe_subscription_id",
        "stripe_customer_id",
        "status_assinatura",
    }

    acessos = [
        no for no in ast.walk(ramo)
        if isinstance(no, ast.Attribute)
        and isinstance(no.value, ast.Name)
        and no.value.id == "empresa_adiada"
        and no.attr in campos
    ]

    assert len(acessos) >= 3
    assert all(
        no.lineno > linha_bloqueio for no in acessos
    )


def test_finalizacao_exige_validacao_e_commit():
    ramo = ramo_adiado()

    externas = chamadas(
        ramo, "obter_assinatura_stripe_validada"
    )

    commits = chamadas(ramo, "db.commit")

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

    assert len(externas) == 1
    assert len(finalizacoes) == 1
    assert len(commits) == 1

    assert (
        externas[0].lineno
        < finalizacoes[0].lineno
        < commits[0].lineno
    )
