from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from fastapi import HTTPException

from routers import saas_router


def preparar_empresa(*, ativo, bloqueado):
    empresa = SimpleNamespace(
        id=42,
        nome="Empresa Original",
        slug="empresa-original",
        email="original@example.com",
        plano_ativo=ativo,
        acesso_bloqueado_admin=bloqueado,
    )

    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = (
        empresa
    )

    return empresa, db


def executar_edicao(db, **campos):
    dados = saas_router.AtualizacaoDadosBarbearia(**campos)

    with (
        patch.object(
            saas_router,
            "validar_slug_email_unicos",
        ),
        patch.object(
            saas_router,
            "sincronizar_audiencia_engenharia_bits",
        ),
        patch.object(
            saas_router,
            "serializar_barbearia_saas",
            return_value={"id": 42},
        ),
    ):
        return saas_router.atualizar_dados_barbearia(
            barbearia_id=42,
            dados=dados,
            db=db,
            _usuario_admin="admin-teste",
        )


@pytest.mark.parametrize(
    "ativo_inicial,bloqueio_inicial,novo_ativo,bloqueio_esperado",
    [
        (True, False, False, True),
        (False, True, True, False),
    ],
)
def test_edicao_explicita_sincroniza_bloqueio(
    ativo_inicial,
    bloqueio_inicial,
    novo_ativo,
    bloqueio_esperado,
):
    empresa, db = preparar_empresa(
        ativo=ativo_inicial,
        bloqueado=bloqueio_inicial,
    )

    executar_edicao(db, plano_ativo=novo_ativo)

    assert empresa.plano_ativo is novo_ativo
    assert empresa.acesso_bloqueado_admin is bloqueio_esperado

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(empresa)


def test_editar_nome_preserva_bloqueio():
    empresa, db = preparar_empresa(
        ativo=False,
        bloqueado=True,
    )

    executar_edicao(db, nome="Empresa Atualizada")

    assert empresa.nome == "Empresa Atualizada"
    assert empresa.plano_ativo is False
    assert empresa.acesso_bloqueado_admin is True


def test_omitir_plano_preserva_legado_indefinido():
    empresa, db = preparar_empresa(
        ativo=False,
        bloqueado=None,
    )

    executar_edicao(db, nome="Empresa Atualizada")

    assert empresa.plano_ativo is False
    assert empresa.acesso_bloqueado_admin is None


def test_empresa_inexistente_retorna_404():
    db = Mock()
    db.query.return_value.filter.return_value.first.return_value = (
        None
    )

    with pytest.raises(HTTPException) as erro:
        executar_edicao(db, plano_ativo=False)

    assert erro.value.status_code == 404
    db.commit.assert_not_called()
