import pytest

from routers.saas_router import normalizar_plano_publico


@pytest.mark.parametrize(
    "entrada,esperado",
    [
        ("teste", "teste"),
        ("essencial", "essencial"),
        ("profissional", "profissional"),
        ("empresa", "empresa"),
        ("mensal", "essencial"),
        ("trimestral", "profissional"),
        ("anual", "empresa"),
        (" ESSENCIAL ", "essencial"),
        (" PROFISSIONAL ", "profissional"),
        (" EMPRESA ", "empresa"),
        ("desconhecido", "teste"),
        ("", "teste"),
        (None, "teste"),
    ],
)
def test_normalizacao_plano_publico(
    entrada,
    esperado,
):
    assert normalizar_plano_publico(entrada) == esperado
