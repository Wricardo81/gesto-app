import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]

if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from security import montar_contexto_usuario


def contexto(**campos):
    return montar_contexto_usuario({
        "sub": "tenant-a",
        "tenant_slug": "tenant-a",
        "role": "tenant_admin",
        **campos,
    })


@pytest.mark.parametrize(
    ("papel", "esperado"),
    [
        ("gestor", "gestor"),
        ("recepcao", "recepcao"),
        ("prestador", "prestador"),
    ],
)
def test_papel_explicito_e_preservado(papel, esperado):
    resultado = contexto(papel=papel)
    assert resultado["papel"] == esperado


def test_administrador_legado_permanece_gestor():
    resultado = contexto()
    assert resultado["papel"] == "gestor"


def test_papel_operacional_desconhecido_nao_vira_gestor():
    resultado = contexto(
        papel="papel_inexistente",
        usuario_operacional_id=15,
    )

    assert resultado["papel"] != "gestor"


def test_papel_operacional_ausente_nao_vira_gestor():
    resultado = contexto(
        usuario_operacional_id=15,
    )

    assert resultado["papel"] != "gestor"


def test_permissoes_invalidas_nao_concedem_acesso_global():
    resultado = contexto(
        papel="prestador",
        usuario_operacional_id=15,
        permissoes="*",
    )

    assert resultado["permissoes"] == []
