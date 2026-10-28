from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException

from routers import saas_router


def preparar_empresa(*, ativa):
    empresa = SimpleNamespace(
        id=42,
        slug="empresa-teste",
        plano_ativo=not ativa,
        acesso_bloqueado_admin=ativa,
        status_assinatura=(
            "desativada" if ativa else "trial"
        ),
        status_pagamento=(
            "cancelado" if ativa else "trial"
        ),
    )

    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = (
        empresa
    )

    return empresa, db


@pytest.mark.parametrize(
    "ativa,bloqueado",
    [
        (True, False),
        (False, True),
    ],
)
def test_ativacao_sincroniza_bloqueio_admin(
    ativa,
    bloqueado,
):
    empresa, db = preparar_empresa(ativa=ativa)

    with (
        patch.object(
            saas_router,
            "capturar_estado_assinatura",
            return_value=object(),
        ),
        patch.object(
            saas_router,
            "registrar_evento_ciclo_vida_assinatura",
        ) as registrar_evento,
        patch.object(
            saas_router,
            "serializar_barbearia_saas",
            return_value={"id": 42},
        ),
    ):
        resultado = (
            saas_router.atualizar_ativacao_empresa_saas(
                barbearia_id=42,
                dados=saas_router.AtualizarAtivacaoEmpresaSaas(
                    ativa=ativa
                ),
                db=db,
                _saas_admin="admin-teste",
            )
        )

    assert empresa.plano_ativo is ativa
    assert empresa.acesso_bloqueado_admin is bloqueado

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(empresa)
    registrar_evento.assert_called_once()

    assert "mensagem" in resultado


def test_empresa_inexistente_retorna_404():
    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = (
        None
    )

    with pytest.raises(HTTPException) as erro:
        saas_router.atualizar_ativacao_empresa_saas(
            barbearia_id=404,
            dados=saas_router.AtualizarAtivacaoEmpresaSaas(
                ativa=False
            ),
            db=db,
            _saas_admin="admin-teste",
        )

    assert erro.value.status_code == 404
    db.commit.assert_not_called()


def test_desativacao_preserva_status_cancelado():
    empresa, db = preparar_empresa(ativa=False)

    with (
        patch.object(
            saas_router,
            "capturar_estado_assinatura",
            return_value=object(),
        ),
        patch.object(
            saas_router,
            "registrar_evento_ciclo_vida_assinatura",
        ),
        patch.object(
            saas_router,
            "serializar_barbearia_saas",
            return_value={"id": 42},
        ),
    ):
        saas_router.atualizar_ativacao_empresa_saas(
            barbearia_id=42,
            dados=saas_router.AtualizarAtivacaoEmpresaSaas(
                ativa=False
            ),
            db=db,
            _saas_admin="admin-teste",
        )

    assert empresa.status_assinatura == "desativada"
    assert empresa.status_pagamento == "cancelado"
