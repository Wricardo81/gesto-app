from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from database import SessaoLocal
from services import servico_service
from security import (
    obter_contexto_usuario_logado,
    validar_tenant_logado,
)


router = APIRouter()


def get_db():
    db = SessaoLocal()

    try:
        yield db
    finally:
        db.close()


def validar_acesso_gestao_servicos(
    contexto_usuario: dict,
) -> None:
    papel = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = {
        str(permissao).strip()
        for permissao
        in (
            contexto_usuario.get("permissoes")
            or []
        )
        if str(permissao).strip()
    }

    if (
        papel == "gestor"
        or "*" in permissoes
        or "gerenciar_servicos" in permissoes
    ):
        return

    raise HTTPException(
        status_code=403,
        detail=(
            "Usuario sem permissao para "
            "gerenciar servicos."
        ),
    )


@router.get("/api/{tenant_slug}/servicos")
def listar_servicos(
    tenant_slug: str,
    db: Session = Depends(get_db),
):
    return servico_service.listar_servicos(
        db,
        tenant_slug,
    )


@router.post("/api/{tenant_slug}/servicos")
def cadastrar_servico(
    tenant_slug: str,
    dados: servico_service.NovoServico,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_gestao_servicos(
        contexto_usuario
    )
    return servico_service.cadastrar_novo_servico(
        db,
        tenant_slug,
        dados,
    )


@router.put(
    "/api/{tenant_slug}/servicos/{servico_id}"
)
def editar_servico(
    tenant_slug: str,
    servico_id: int,
    dados: servico_service.AtualizarServico,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_gestao_servicos(
        contexto_usuario
    )
    return servico_service.atualizar_servico(
        db,
        tenant_slug,
        servico_id,
        dados,
    )


@router.delete(
    "/api/{tenant_slug}/servicos/{servico_id}"
)
def remover_servico(
    tenant_slug: str,
    servico_id: int,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_gestao_servicos(
        contexto_usuario
    )
    return servico_service.deletar_servico(
        db,
        servico_id,
        tenant_slug,
    )
