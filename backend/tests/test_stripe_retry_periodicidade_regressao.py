import ast

from pathlib import Path



import pytest





ROUTER = (

    Path(__file__).resolve().parents[1]

    / "routers"

    / "assinatura_stripe_router.py"

)





def obter_funcao_checkout():

    arvore = ast.parse(

        ROUTER.read_text(encoding="utf-8-sig")

    )



    return next(

        item

        for item in arvore.body

        if isinstance(item, ast.FunctionDef)

        and item.name == "criar_checkout_stripe_para_barbearia"

    )





def obter_chamadas_checkout():
    funcao = obter_funcao_checkout()

    ramo = next(
        no for no in funcao.body
        if isinstance(no, ast.If)
        and "stripe_checkout_reserva_ativa" in ast.unparse(no.test)
    )

    # Apenas as duas criacoes do fluxo legado.
    return sorted(
        (
            item
            for no in ramo.orelse
            for item in ast.walk(no)
            if isinstance(item, ast.Call)
            and isinstance(item.func, ast.Name)
            and item.func.id == "criar_sessao_checkout_stripe"
        ),
        key=lambda item: item.lineno,
    )





@pytest.mark.parametrize(

    "indice",

    [0, 1],

)

def test_ambas_tentativas_preservam_periodicidade(indice):

    chamadas = obter_chamadas_checkout()



    assert len(chamadas) == 2



    argumentos = {

        argumento.arg: argumento.value

        for argumento in chamadas[indice].keywords

    }



    assert "periodicidade" in argumentos



    valor = argumentos["periodicidade"]



    assert isinstance(valor, ast.Attribute)

    assert isinstance(valor.value, ast.Name)

    assert valor.value.id == "plano"

    assert valor.attr == "periodicidade"





def test_retry_apenas_para_customer_invalido():

    funcao = obter_funcao_checkout()



    tratamentos = [

        item

        for item in ast.walk(funcao)

        if isinstance(item, ast.ExceptHandler)

        and item.name == "erro"

    ]



    encontrado = False



    for tratamento in tratamentos:

        for item in tratamento.body:

            if not isinstance(item, ast.If):

                continue



            condicao = ast.unparse(item.test)



            if (

                "erro_stripe_customer_invalido(erro)"

                in condicao

                and "barbearia.stripe_customer_id"

                in condicao

            ):

                chamadas_retry = [

                    chamada

                    for comando in item.body

                    for chamada in ast.walk(comando)

                    if isinstance(chamada, ast.Call)

                    and isinstance(chamada.func, ast.Name)

                    and chamada.func.id

                    == "criar_sessao_checkout_stripe"

                ]



                assert len(chamadas_retry) == 1

                assert item.orelse

                assert any(

                    isinstance(comando, ast.Raise)

                    for comando in ast.walk(

                        ast.Module(

                            body=item.orelse,

                            type_ignores=[],

                        )

                    )

                )



                encontrado = True



    assert encontrado, "Protecao do retry nao encontrada."
