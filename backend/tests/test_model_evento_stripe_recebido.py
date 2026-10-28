import ast
from pathlib import Path


MODELS = (
    Path(__file__).resolve().parents[1]
    / "models.py"
)


def obter_modelo_stripe():
    codigo = MODELS.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(MODELS))

    modelos = [
        no for no in arvore.body
        if isinstance(no, ast.ClassDef)
        and no.name == "EventoStripeRecebido"
    ]

    assert len(modelos) == 1, (
        "Modelo EventoStripeRecebido ainda nao implementado."
    )

    return modelos[0]


def obter_atributos(modelo):
    atributos = {}

    for no in modelo.body:
        if isinstance(no, ast.Assign):
            for alvo in no.targets:
                if isinstance(alvo, ast.Name):
                    atributos[alvo.id] = no.value

    return atributos


def obter_argumento_coluna(coluna, nome):
    assert isinstance(coluna, ast.Call)
    assert isinstance(coluna.func, ast.Name)
    assert coluna.func.id == "Column"

    for argumento in coluna.keywords:
        if argumento.arg == nome:
            return ast.literal_eval(argumento.value)

    return None


def test_modelo_tem_tabela_propria():
    modelo = obter_modelo_stripe()
    atributos = obter_atributos(modelo)

    assert "__tablename__" in atributos
    assert ast.literal_eval(
        atributos["__tablename__"]
    ) == "eventos_stripe_recebidos"


def test_stripe_event_id_e_obrigatorio_e_unico():
    modelo = obter_modelo_stripe()
    atributos = obter_atributos(modelo)

    assert "stripe_event_id" in atributos

    coluna = atributos["stripe_event_id"]

    assert obter_argumento_coluna(coluna, "nullable") is False

    # A unicidade pode ser declarada na coluna ou na tabela.
    unico_coluna = (
        obter_argumento_coluna(coluna, "unique") is True
    )

    restricao_tabela = False

    for no in ast.walk(modelo):
        if not isinstance(no, ast.Call):
            continue

        if not isinstance(no.func, ast.Name):
            continue

        if no.func.id != "UniqueConstraint":
            continue

        if any(
            isinstance(arg, ast.Constant)
            and arg.value == "stripe_event_id"
            for arg in no.args
        ):
            restricao_tabela = True

    assert unico_coluna or restricao_tabela, (
        "stripe_event_id precisa de unicidade no banco."
    )


def test_modelo_contem_campos_operacionais():
    modelo = obter_modelo_stripe()
    atributos = obter_atributos(modelo)

    obrigatorios = {
        "tipo_evento",
        "status",
        "criado_stripe_em",
        "recebido_em",
        "processado_em",
        "erro",
    }

    faltantes = obrigatorios - atributos.keys()

    assert not faltantes, (
        f"Campos operacionais ausentes: {sorted(faltantes)}"
    )


def test_status_e_tipo_evento_sao_obrigatorios():
    modelo = obter_modelo_stripe()
    atributos = obter_atributos(modelo)

    for campo in ("tipo_evento", "status"):
        assert campo in atributos

        assert obter_argumento_coluna(
            atributos[campo], "nullable"
        ) is False
