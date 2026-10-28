import ast
import os
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

import pytest


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


def carregar_funcao():
    arvore = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig")
    )

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "timestamp_para_datetime"
    ]

    assert len(funcoes) == 1

    ambiente = {
        "datetime": datetime,
        "UTC": UTC,
        "Any": object,
    }

    modulo = ast.fix_missing_locations(
        ast.Module(body=funcoes, type_ignores=[])
    )

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return ambiente["timestamp_para_datetime"]


@pytest.mark.parametrize(
    "valor, esperado",
    [
        (0, None),
        (None, None),
        ("invalido", None),
        ("", None),
        (1790000000, datetime.fromtimestamp(1790000000, UTC).replace(tzinfo=None)),
        ("1790000000", datetime.fromtimestamp(1790000000, UTC).replace(tzinfo=None)),
    ],
)
def test_conversao_timestamp_utc_e_invalidos(valor, esperado):
    converter = carregar_funcao()

    resultado = converter(valor)

    assert resultado == esperado

    if resultado is not None:
        assert resultado.tzinfo is None


def test_timestamp_independe_do_timezone_do_servidor():
    # Executa em processo separado para nao alterar o timezone
    # de outros testes do pytest.
    codigo = """
import ast
import os
import time
from datetime import datetime, UTC
from pathlib import Path

if hasattr(time, "tzset"):
    os.environ["TZ"] = "Etc/GMT+3"
    time.tzset()
else:
    import ctypes
    libc = ctypes.CDLL("ucrtbase")
    os.environ["TZ"] = "GMT+3"
    libc._tzset()

router = Path(os.environ["BITS_STRIPE_ROUTER_TEST"])
arvore = ast.parse(router.read_text(encoding="utf-8-sig"))
funcao = next(
    no for no in arvore.body
    if isinstance(no, ast.FunctionDef)
    and no.name == "timestamp_para_datetime"
)
ambiente = {"datetime": datetime, "UTC": UTC, "Any": object}
exec(
    compile(
        ast.fix_missing_locations(
            ast.Module(body=[funcao], type_ignores=[])
        ),
        str(router),
        "exec",
    ),
    ambiente,
)

resultado = ambiente["timestamp_para_datetime"](1790000000)
esperado = datetime.fromtimestamp(
    1790000000, UTC
).replace(tzinfo=None)

assert resultado == esperado, (
    f"Conversao depende do fuso local: {resultado} != {esperado}"
)
"""

    ambiente = os.environ.copy()
    ambiente["BITS_STRIPE_ROUTER_TEST"] = str(ROUTER)

    resultado = subprocess.run(
        [sys.executable, "-c", codigo],
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=15,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + resultado.stderr
    )
