
from unittest.mock import Mock

import pytest

from test_cliente_final_cadastro_transacional_592 import (
    engine,
    executar,
    contar,
)


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("aceite_termos", False),
        ("ciencia_privacidade", False),
        ("aceite_termos", "true"),
        ("ciencia_privacidade", 1),
    ],
)
def test_593_rejeita_aceite_invalido(
    engine,
    campo,
    valor,
):
    envio = Mock(return_value={"accepted": True})

    with pytest.raises(ValueError):
        executar(
            engine,
            envio,
            **{campo: valor},
        )

    assert contar(engine) == (0, 0, 0)
    envio.assert_not_called()
