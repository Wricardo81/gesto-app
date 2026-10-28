from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException

from routers import saas_router


@pytest.mark.parametrize(
    "ativo_inicial,bloqueio_inicial,ativo_final,bloqueio_final",
    [
        (True, False, False, True),
        (False, True, True, False),
    ],
)
def test_alternancia_manual_sincroniza_bloqueio(
    ativo_inicial,
    bloqueio_inicial,
    ativo_final,
    bloqueio_final,
):
    empresa = SimpleNamespace(
        id=42,
        plano_ativo=ativo_inicial,
        acesso_bloqueado_admin=bloqueio_inicial,
    )

    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = (
        empresa
    )

    with patch.object(
        saas_router,
        "serializar_barbearia_saas",
        return_value={"id": 42},
    ):
        resultado = saas_router.alterar_status_assinatura(
            barbearia_id=42,
            db=db,
            _usuario_admin="admin-teste",
        )

    assert empresa.plano_ativo is ativo_final
    assert empresa.acesso_bloqueado_admin is bloqueio_final
    assert resultado["barbearia"]["id"] == 42

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(empresa)


def test_alternancia_manual_empresa_inexistente():
    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = (
        None
    )

    with pytest.raises(HTTPException) as erro:
        saas_router.alterar_status_assinatura(
            barbearia_id=404,
            db=db,
            _usuario_admin="admin-teste",
        )

    assert erro.value.status_code == 404
    db.commit.assert_not_called()
