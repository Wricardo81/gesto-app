"""Autorizacao comercial de recursos com plano obtido do banco."""

from fastapi import HTTPException
from sqlalchemy.orm import Session

import models
from services.recursos_plano_service import plano_permite_recurso


def exigir_recurso_plano(
    db: Session,
    tenant_slug: str,
    recurso: str,
) -> None:
    empresa = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.slug == tenant_slug)
        .first()
    )

    if empresa is None:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado.",
        )

    if not plano_permite_recurso(
        empresa.plano_codigo,
        recurso,
    ):
        raise HTTPException(
            status_code=403,
            detail={
                "codigo": "RECURSO_INDISPONIVEL_PLANO",
                "mensagem": "Recurso indisponivel no plano contratado.",
                "recurso": recurso,
            },
        )
