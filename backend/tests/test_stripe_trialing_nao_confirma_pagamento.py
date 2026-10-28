import ast
from pathlib import Path


ROUTER = (
    Path(__file__).resolve().parents[1]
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


def ramo_que_trata_trialing():
    funcao = obter_funcao()
    ramos = []

    for no in ast.walk(funcao):
        if not isinstance(no, ast.If):
            continue

        # Examinamos apenas a condicao do IF.
        condicao = ast.unparse(no.test)

        if (
            "status_stripe" in condicao
            and "'trialing'" in condicao
        ):
            ramos.append(no)

    assert len(ramos) == 1, (
        "Esperado um ramo explicito para trialing."
    )

    return ramos[0]


def test_trialing_tem_tratamento_identificavel():
    assert ramo_que_trata_trialing() is not None


def test_trialing_nao_e_classificado_como_pagamento_recebido():
    ramo = ramo_que_trata_trialing()

    atribuicoes = []

    for no in ramo.body:
        for item in ast.walk(no):
            if not isinstance(item, ast.Assign):
                continue

            for alvo in item.targets:
                if isinstance(alvo, ast.Attribute):
                    if alvo.attr in {
                        "status_pagamento",
                        "ultimo_pagamento_em",
                    }:
                        atribuicoes.append(
                            (alvo.attr, ast.unparse(item.value))
                        )

    assert not any(
        campo == "status_pagamento"
        and valor == "'em_dia'"
        for campo, valor in atribuicoes
    ), (
        "Uma assinatura trialing nao pode receber "
        "automaticamente status_pagamento='em_dia'. "
        f"Atribuicoes encontradas: {atribuicoes}"
    )

    assert not any(
        campo == "ultimo_pagamento_em"
        for campo, _ in atribuicoes
    ), (
        "Uma assinatura trialing nao comprova "
        "a data de pagamento recebido."
    )
