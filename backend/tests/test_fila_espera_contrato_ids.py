import pytest
from pydantic import ValidationError

from services.fila_espera_service import (
    ConverterFilaEsperaAgendamento,
)


def test_conversao_legada_sem_ids_continua_compativel():
    dados = ConverterFilaEsperaAgendamento(
        data="2026-11-10",
        horario="10:00",
        profissional="Ana",
    )

    assert dados.data == "2026-11-10"
    assert dados.horario == "10:00"
    assert dados.profissional == "Ana"
    assert dados.servico_id is None
    assert dados.profissional_id is None


def test_conversao_aceita_ids_estaveis():
    dados = ConverterFilaEsperaAgendamento(
        data="2026-11-10",
        horario="10:00",
        profissional="Ana",
        servico_id=12,
        profissional_id=34,
    )

    assert dados.servico_id == 12
    assert dados.profissional_id == 34


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("servico_id", 0),
        ("servico_id", -1),
        ("profissional_id", 0),
        ("profissional_id", -1),
    ],
)
def test_conversao_rejeita_ids_nao_positivos(
    campo,
    valor,
):
    entrada = {
        "horario": "10:00",
        campo: valor,
    }

    with pytest.raises(ValidationError):
        ConverterFilaEsperaAgendamento(**entrada)
