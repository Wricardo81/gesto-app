from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import SessaoLocal
from security import (
    obter_contexto_usuario_logado,
    validar_tenant_logado,
)
from services import comissao_service
from services.autorizacao_recursos_plano_service import exigir_recurso_plano
from services.recursos_plano_service import RECURSO_COMISSOES_REPASSES


router = APIRouter()


def validar_acesso_financeiro_gestor(
    contexto_usuario: dict,
) -> None:
    if contexto_usuario.get("papel") != "gestor":
        raise HTTPException(
            status_code=403,
            detail=(
                "Apenas o gestor pode acessar "
                "o financeiro geral."
            ),
        )


def obter_profissional_financeiro_proprio(
    contexto_usuario: dict,
) -> str:
    papel = str(
        contexto_usuario.get("papel_operacional")
        or contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = set(
        contexto_usuario.get("permissoes")
        or []
    )

    permitido = (
        "*" in permissoes
        or "ver_financeiro_proprio" in permissoes
        or "ver_comissao_propria" in permissoes
    )

    if papel != "prestador" or not permitido:
        raise HTTPException(
            status_code=403,
            detail=(
                "Acesso permitido apenas ao profissional "
                "para consulta do proprio financeiro."
            ),
        )

    profissional_nome = str(
        contexto_usuario.get("profissional_nome")
        or ""
    ).strip()

    if not profissional_nome:
        raise HTTPException(
            status_code=403,
            detail="Prestador sem profissional vinculado.",
        )

    return profissional_nome

def get_db():
    db = SessaoLocal()

    try:
        yield db
    finally:
        db.close()


@router.get("/api/{tenant_slug}/comissoes/pendentes")
def listar_comissoes_pendentes(
    tenant_slug: str,
    profissional_nome: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_financeiro_gestor(
        contexto_usuario
    )

    exigir_recurso_plano(
        db,
        tenant_slug,
        RECURSO_COMISSOES_REPASSES,
    )

    return comissao_service.listar_comissoes_pendentes(
        db=db,
        tenant_slug=tenant_slug,
        profissional_nome=profissional_nome,
    )


@router.post("/api/{tenant_slug}/repasses")
def registrar_repasse_profissional(
    tenant_slug: str,
    dados: comissao_service.NovoRepasseProfissional,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_financeiro_gestor(
        contexto_usuario
    )

    exigir_recurso_plano(
        db,
        tenant_slug,
        RECURSO_COMISSOES_REPASSES,
    )

    registrado_por = (
        contexto_usuario.get("email")
        or contexto_usuario.get("nome")
        or contexto_usuario.get("sub")
    )

    try:
        return comissao_service.registrar_repasse_profissional(
            db=db,
            tenant_slug=tenant_slug,
            dados=dados,
            registrado_por=registrado_por,
        )

    except ValueError as exc:
        db.rollback()

        from fastapi import HTTPException

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.get("/api/{tenant_slug}/repasses")
def listar_repasses_profissionais(
    tenant_slug: str,
    profissional_nome: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_financeiro_gestor(
        contexto_usuario
    )

    exigir_recurso_plano(
        db,
        tenant_slug,
        RECURSO_COMISSOES_REPASSES,
    )

    return comissao_service.listar_repasses_profissionais(
        db=db,
        tenant_slug=tenant_slug,
        profissional_nome=profissional_nome,
    )


@router.get("/api/{tenant_slug}/repasses/{repasse_id}")
def obter_repasse_profissional(
    tenant_slug: str,
    repasse_id: int,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_financeiro_gestor(
        contexto_usuario
    )

    exigir_recurso_plano(
        db,
        tenant_slug,
        RECURSO_COMISSOES_REPASSES,
    )

    repasse = comissao_service.obter_repasse_profissional(
        db=db,
        tenant_slug=tenant_slug,
        repasse_id=repasse_id,
    )

    if not repasse:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=404,
            detail="Repasse nao encontrado.",
        )

    return repasse


@router.get("/api/{tenant_slug}/meu-financeiro")
def obter_meu_financeiro(
    tenant_slug: str,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    profissional_nome = (
        obter_profissional_financeiro_proprio(
            contexto_usuario
        )
    )

    return (
        comissao_service
        .obter_meu_financeiro_profissional(
            db=db,
            tenant_slug=tenant_slug,
            profissional_nome=profissional_nome,
        )
    )

# ==========================================================
# RELATORIO_FINANCEIRO_HTTP_V1
# ==========================================================

@router.get(
    "/api/{tenant_slug}/relatorio-financeiro"
)
def obter_relatorio_financeiro(
    tenant_slug: str,
    data_inicio: date = Query(...),
    data_fim: date = Query(...),
    profissional_nome: Optional[str] = Query(
        default=None
    ),
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_financeiro_gestor(
        contexto_usuario
    )

    exigir_recurso_plano(
        db,
        tenant_slug,
        RECURSO_COMISSOES_REPASSES,
    )

    try:
        return (
            comissao_service
            .obter_relatorio_financeiro_periodo(
                db=db,
                tenant_slug=tenant_slug,
                data_inicio=data_inicio,
                data_fim=data_fim,
                profissional_nome=profissional_nome,
            )
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc
