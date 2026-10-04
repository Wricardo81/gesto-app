import pytest
from fastapi import HTTPException

from routers import servico_router
from services import servico_service


def contexto(
    papel="recepcao",
    permissoes=None,
):
    return {
        "papel": papel,
        "permissoes": permissoes or [],
    }


def test_gestor_pode_gerenciar_servicos():
    servico_router.validar_acesso_gestao_servicos(
        contexto(
            papel="gestor",
        )
    )


def test_wildcard_pode_gerenciar_servicos():
    servico_router.validar_acesso_gestao_servicos(
        contexto(
            permissoes=["*"],
        )
    )


def test_permissao_explicita_pode_gerenciar_servicos():
    servico_router.validar_acesso_gestao_servicos(
        contexto(
            permissoes=[
                "gerenciar_servicos",
            ],
        )
    )


def test_apenas_ver_servicos_nao_pode_gerenciar():
    with pytest.raises(
        HTTPException
    ) as erro:
        servico_router.validar_acesso_gestao_servicos(
            contexto(
                permissoes=[
                    "ver_servicos",
                ],
            )
        )

    assert erro.value.status_code == 403


def test_post_bloqueia_usuario_sem_permissao():
    with pytest.raises(
        HTTPException
    ) as erro:
        servico_router.cadastrar_servico(
            tenant_slug="tenant-a",
            dados=servico_service.NovoServico(
                nome="Teste",
                preco=50,
                duracao=30,
            ),
            db=None,
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                permissoes=["ver_servicos"],
            ),
        )

    assert erro.value.status_code == 403


def test_put_bloqueia_usuario_sem_permissao():
    with pytest.raises(
        HTTPException
    ) as erro:
        servico_router.editar_servico(
            tenant_slug="tenant-a",
            servico_id=1,
            dados=servico_service.AtualizarServico(
                nome="Teste",
                preco=50,
                duracao=30,
            ),
            db=None,
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                permissoes=["ver_servicos"],
            ),
        )

    assert erro.value.status_code == 403


def test_delete_bloqueia_usuario_sem_permissao():
    with pytest.raises(
        HTTPException
    ) as erro:
        servico_router.remover_servico(
            tenant_slug="tenant-a",
            servico_id=1,
            db=None,
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                permissoes=["ver_servicos"],
            ),
        )

    assert erro.value.status_code == 403
