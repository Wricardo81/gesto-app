from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)
from sqlalchemy.orm import Session

from database import SessaoLocal
from security import (
    obter_contexto_usuario_logado,
    validar_tenant_logado,
)
from services import estoque_service


router = APIRouter(
    tags=["Estoque"],
)


# ==========================================================
# ESTOQUE_HTTP_V1
# ==========================================================


def get_db():
    db = SessaoLocal()

    try:
        yield db
    finally:
        db.close()


def validar_acesso_estoque(
    contexto_usuario: dict,
) -> None:
    papel = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = set(
        contexto_usuario.get("permissoes")
        or []
    )

    if "*" in permissoes:
        return

    if papel in {
        "gestor",
        "recepcao",
    }:
        return

    raise HTTPException(
        status_code=403,
        detail=(
            "Usuario sem permissao "
            "para gerenciar estoque."
        ),
    )


def obter_registrado_por(
    contexto_usuario: dict,
) -> str | None:
    return (
        contexto_usuario.get("email")
        or contexto_usuario.get("nome")
        or contexto_usuario.get("sub")
    )


@router.post(
    "/api/{tenant_slug}/estoque/produtos"
)
def cadastrar_produto_estoque(
    tenant_slug: str,
    dados: estoque_service.NovoProdutoEstoque,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_estoque(
        contexto_usuario
    )

    try:
        return estoque_service.criar_produto(
            db=db,
            tenant_slug=tenant_slug,
            dados=dados,
            registrado_por=obter_registrado_por(
                contexto_usuario
            ),
        )

    except ValueError as exc:
        db.rollback()

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.get(
    "/api/{tenant_slug}/estoque/produtos"
)
def obter_produtos_estoque(
    tenant_slug: str,
    incluir_inativos: bool = Query(
        default=False
    ),
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_estoque(
        contexto_usuario
    )

    return estoque_service.listar_produtos(
        db=db,
        tenant_slug=tenant_slug,
        somente_ativos=not incluir_inativos,
    )


@router.post(
    "/api/{tenant_slug}/estoque/"
    "produtos/{produto_id}/movimentacoes"
)
def registrar_movimentacao_estoque(
    tenant_slug: str,
    produto_id: int,
    dados: estoque_service.NovaMovimentacaoEstoque,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_estoque(
        contexto_usuario
    )

    try:
        return estoque_service.movimentar_estoque(
            db=db,
            tenant_slug=tenant_slug,
            produto_id=produto_id,
            dados=dados,
            registrado_por=obter_registrado_por(
                contexto_usuario
            ),
        )

    except LookupError as exc:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )

    except ValueError as exc:
        db.rollback()

        raise HTTPException(
            status_code=422,
            detail=str(exc),
        )


@router.get(
    "/api/{tenant_slug}/estoque/movimentacoes"
)
def obter_movimentacoes_estoque(
    tenant_slug: str,
    produto_id: int | None = Query(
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
    validar_acesso_estoque(
        contexto_usuario
    )

    try:
        return estoque_service.listar_movimentacoes(
            db=db,
            tenant_slug=tenant_slug,
            produto_id=produto_id,
        )

    except LookupError as exc:
        raise HTTPException(
            status_code=404,
            detail=str(exc),
        )


@router.get(
    "/api/{tenant_slug}/estoque/alertas"
)
def obter_alertas_estoque(
    tenant_slug: str,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_estoque(
        contexto_usuario
    )

    return (
        estoque_service
        .listar_alertas_estoque_baixo(
            db=db,
            tenant_slug=tenant_slug,
        )
    )
