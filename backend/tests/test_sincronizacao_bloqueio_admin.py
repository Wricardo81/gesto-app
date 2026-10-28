from types import SimpleNamespace

import pytest

from services import politica_acesso_assinatura as politica


@pytest.mark.parametrize(
    "ativo,bloqueado",
    [
        (True, False),
        (False, True),
    ],
)
def test_decisao_admin_sincroniza_campos(ativo, bloqueado):
    empresa = SimpleNamespace(
        plano_ativo=not ativo,
        acesso_bloqueado_admin=None,
    )

    politica.registrar_decisao_administrativa(
        empresa,
        ativo=ativo,
    )

    assert empresa.plano_ativo is ativo
    assert empresa.acesso_bloqueado_admin is bloqueado


def test_bloqueio_admin_expresso():
    empresa = SimpleNamespace(
        plano_ativo=True,
        acesso_bloqueado_admin=False,
    )

    politica.registrar_decisao_administrativa(
        empresa,
        ativo=False,
    )

    assert empresa.plano_ativo is False
    assert empresa.acesso_bloqueado_admin is True


def test_desbloqueio_admin_expresso():
    empresa = SimpleNamespace(
        plano_ativo=False,
        acesso_bloqueado_admin=True,
    )

    politica.registrar_decisao_administrativa(
        empresa,
        ativo=True,
    )

    assert empresa.plano_ativo is True
    assert empresa.acesso_bloqueado_admin is False


def test_entrada_invalida_nao_modifica_empresa():
    empresa = SimpleNamespace(
        plano_ativo=False,
        acesso_bloqueado_admin=True,
    )

    with pytest.raises((TypeError, ValueError)):
        politica.registrar_decisao_administrativa(
            empresa,
            ativo="true",
        )

    assert empresa.plano_ativo is False
    assert empresa.acesso_bloqueado_admin is True
