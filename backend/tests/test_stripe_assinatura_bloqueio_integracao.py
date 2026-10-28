import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


def obter_funcao():
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "atualizar_barbearia_por_assinatura"
    ]

    assert len(funcoes) == 1
    return funcoes[0]


def chamadas_bloqueio(funcao):
    return [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "bloquear_barbearia_stripe"
    ]


def test_assinatura_usa_bloqueio_por_empresa():
    funcao = obter_funcao()
    chamadas = chamadas_bloqueio(funcao)

    assert len(chamadas) == 1, (
        "Atualizacao de assinatura deve adquirir "
        "bloqueio transacional por empresa."
    )

    chamada = chamadas[0]

    assert len(chamada.args) == 2
    assert isinstance(chamada.args[0], ast.Name)
    assert chamada.args[0].id == "db"

    # A busca da empresa nao deve contornar o bloqueio.
    consultas_diretas = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and no.func.attr == "query"
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
        and no.args
        and ast.unparse(no.args[0]) == "models.Barbearia"
    ]

    assert not consultas_diretas, (
        "Consulta direta de Barbearia deve ser "
        "substituida pelo helper com FOR UPDATE."
    )


def test_bloqueio_antecede_leitura_do_estado_comercial():
    funcao = obter_funcao()
    chamadas = chamadas_bloqueio(funcao)

    assert len(chamadas) == 1
    linha_bloqueio = chamadas[0].lineno

    leituras_estado = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Attribute)
        and isinstance(no.value, ast.Name)
        and no.value.id == "barbearia"
        and no.attr in {
            "status_assinatura",
            "stripe_subscription_id",
            "status_pagamento",
            "plano_ativo",
        }
    ]

    assert leituras_estado
    assert all(
        linha_bloqueio < no.lineno
        for no in leituras_estado
    ), (
        "Estado comercial deve ser acessado "
        "somente apos adquirir bloqueio."
    )

    capturas = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Name)
        and no.func.id == "capturar_estado_assinatura"
    ]

    assert capturas
    assert all(
        linha_bloqueio < no.lineno
        for no in capturas
    )


def test_commit_continua_controlado_pelo_chamador():
    funcao = obter_funcao()

    argumentos = funcao.args.args
    nomes = [argumento.arg for argumento in argumentos]

    assert "commit" in nomes

    chamadas_commit = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
        and isinstance(no.func, ast.Attribute)
        and isinstance(no.func.value, ast.Name)
        and no.func.value.id == "db"
        and no.func.attr == "commit"
    ]

    assert len(chamadas_commit) == 1

    # O commit deve estar protegido por 'if commit'.
    condicionais = [
        no for no in ast.walk(funcao)
        if isinstance(no, ast.If)
        and isinstance(no.test, ast.Name)
        and no.test.id == "commit"
    ]

    assert len(condicionais) == 1

    assert any(
        no in list(ast.walk(condicionais[0]))
        for no in chamadas_commit
    )
