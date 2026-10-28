from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi import HTTPException

from services import acesso_tenant_service as acesso


def tenant(*, ativo, bloqueado, pagamento="pendente", vencimento=None):
    return SimpleNamespace(
        slug="tenant-teste",
        plano_ativo=ativo,
        acesso_bloqueado_admin=bloqueado,
        status_pagamento=pagamento,
        vencimento_plano=vencimento,
        dias_tolerancia=3,
    )


def validar(objeto, *, acesso_politica):
    with (
        patch.object(
            acesso,
            "buscar_tenant_ou_404",
            return_value=objeto,
        ),
        patch(
            "services.acesso_tenant_service.obter_diagnostico_acesso_empresa",
            return_value={
                "acesso_liberado": acesso_politica,
            },
        ),
    ):
        try:
            retorno = acesso.validar_acesso_operacional_tenant(
                db=object(),
                tenant_slug=objeto.slug,
            )
        except HTTPException as erro:
            return erro.status_code

    return retorno


@pytest.mark.parametrize(
    "nome,ativo,bloqueado,pagamento,politica,permitido",
    [
        ("stripe_trial", False, False, "pendente", True, True),
        ("mercado_pago_trial", False, False, "pendente", True, True),
        ("admin_bloqueado", True, True, "em_dia", False, False),
        ("pagamento_cancelado", True, False, "cancelado", False, False),
        ("assinatura_regular", True, False, "em_dia", True, True),
    ],
)
def test_validador_respeita_politica_central(
    nome, ativo, bloqueado, pagamento, politica, permitido
):
    objeto = tenant(
        ativo=ativo,
        bloqueado=bloqueado,
        pagamento=pagamento,
    )

    resultado = validar(objeto, acesso_politica=politica)

    if permitido:
        assert resultado is objeto, nome
    else:
        assert resultado == 402, nome


def test_acesso_central_nao_ignora_bloqueio_financeiro():
    objeto = tenant(
        ativo=True,
        bloqueado=False,
        pagamento="vencido",
    )

    resultado = validar(objeto, acesso_politica=True)

    assert resultado == 402
