"""Contrato de isolamento entre contas administrativas e clientes."""

import pytest
from fastapi import HTTPException

from security import validar_tipo_conta_jwt


def test_cliente_final_nao_e_aceito_como_administrador():
    payload = {
        "sub": "cliente-123",
        "tipo_conta": "cliente_final",
        "role": "tenant_admin",
        "tenant_slug": "engenharia-de-bits-teste",
    }

    with pytest.raises(HTTPException) as erro:
        validar_tipo_conta_jwt(payload)

    assert erro.value.status_code == 401


def test_tipo_administrativo_valido_preservado():
    payload = {
        "sub": "admin-123",
        "tipo_conta": "tenant_admin",
        "role": "tenant_admin",
        "tenant_slug": "engenharia-de-bits-teste",
    }

    assert validar_tipo_conta_jwt(payload) == payload


def test_cliente_nao_pode_simular_usuario_operacional():
    payload = {
        "sub": "cliente-123",
        "tipo_conta": "cliente_final",
        "role": "tenant_admin",
        "usuario_operacional_id": 10,
        "tenant_slug": "engenharia-de-bits-teste",
    }

    with pytest.raises(HTTPException) as erro:
        validar_tipo_conta_jwt(payload)

    assert erro.value.status_code == 401
