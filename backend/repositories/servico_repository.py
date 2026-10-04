from sqlalchemy.orm import Session
import models


def criar_servico(
    db: Session,
    servico: models.ServicoBarbearia,
):
    db.add(servico)
    db.commit()
    db.refresh(servico)
    return servico


def buscar_servicos_por_tenant(
    db: Session,
    tenant_slug: str,
):
    return (
        db.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.barbearia_slug
            == tenant_slug
        )
        .all()
    )


def buscar_servico_por_id(
    db: Session,
    servico_id: int,
    tenant_slug: str,
):
    return (
        db.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.id == servico_id,
            models.ServicoBarbearia.barbearia_slug
            == tenant_slug,
        )
        .first()
    )


def salvar_servico(
    db: Session,
    servico: models.ServicoBarbearia,
):
    db.commit()
    db.refresh(servico)
    return servico


def remover_servico(
    db: Session,
    servico: models.ServicoBarbearia,
    tenant_slug: str,
):
    (
        db.query(models.ServicoProfissional)
        .filter(
            models.ServicoProfissional.barbearia_slug
            == tenant_slug,
            models.ServicoProfissional.servico_id
            == servico.id,
        )
        .delete(synchronize_session=False)
    )

    db.delete(servico)
    db.commit()

    return True
