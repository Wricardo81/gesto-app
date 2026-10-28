import ast
from pathlib import Path

ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


def obter_releitura_e_decisoes():
    arvore = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig")
    )

    webhook = next(
        n for n in arvore.body
        if isinstance(n, ast.AsyncFunctionDef)
        and n.name == "webhook_stripe"
    )

    releituras = [
        n for n in ast.walk(webhook)
        if isinstance(n, ast.Assign)
        and any(
            isinstance(alvo, ast.Name) and alvo.id == "anterior"
            for alvo in n.targets
        )
        and "populate_existing" in ast.unparse(n.value)
        and "with_for_update" in ast.unparse(n.value)
    ]

    assert len(releituras) == 1

    releitura = releituras[0]

    decisoes = [
        n for n in ast.walk(webhook)
        if isinstance(n, ast.If)
        and n.lineno > releitura.end_lineno
        and n.lineno <= releitura.end_lineno + 30
    ]

    return releitura, decisoes


def test_processado_apos_bloqueio_retorna_duplicado():
    releitura, decisoes = obter_releitura_e_decisoes()

    correspondentes = [
        n for n in decisoes
        if "anterior.status == 'processado'"
        in ast.unparse(n.test)
        and "anterior.tipo_evento == tipo_evento"
        in ast.unparse(n.test)
        and any(
            isinstance(retorno, ast.Return)
            and isinstance(retorno.value, ast.Dict)
            and any(
                isinstance(chave, ast.Constant)
                and chave.value == "duplicado"
                and isinstance(valor, ast.Constant)
                and valor.value is True
                for chave, valor in zip(
                    retorno.value.keys,
                    retorno.value.values,
                )
            )
            for instrucao in n.body
            for retorno in ast.walk(instrucao)
        )
    ]

    assert len(correspondentes) == 1, (
        "Falta retorno duplicado=True para evento "
        "processado e de mesmo tipo apos FOR UPDATE."
    )

    assert correspondentes[0].lineno > releitura.end_lineno


def test_estado_inconsistente_continua_protegido():
    _, decisoes = obter_releitura_e_decisoes()

    guardas = [
        n for n in decisoes
        if "anterior is None" in ast.unparse(n.test)
        and "anterior.status != 'adiado'"
        in ast.unparse(n.test)
        and "anterior.tipo_evento != tipo_evento"
        in ast.unparse(n.test)
    ]

    assert len(guardas) == 1, (
        "Guarda para evento ausente, adiado/invalido "
        "ou tipo divergente deve permanecer."
    )
