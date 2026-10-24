from datetime import date

from fastapi import HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

import models


def bloquear_agenda_profissional_dia(
    db: Session,
    *,
    tenant_slug: str,
    profissional_nome: str,
    data_agendamento: date,
    profissional_id: int | None = None,
) -> None:
    """
    Serializa criacoes concorrentes de agendamento
    para o mesmo tenant, profissional e dia.

    PostgreSQL:
    usa advisory transaction lock, liberado
    automaticamente no commit/rollback.

    Outros bancos:
    no-op para manter compatibilidade de testes.
    """
    bind = db.get_bind()

    dialecto = (
        bind.dialect.name
        if bind is not None
        else ""
    )

    if dialecto != "postgresql":
        return

    identidade_profissional = (
        f"id:{profissional_id}"
        if profissional_id is not None
        else profissional_nome
    )

    chave = (
        f"{tenant_slug}|"
        f"{identidade_profissional}|"
        f"{data_agendamento.isoformat()}"
    )

    try:
        db.execute(
            text(
                "SELECT pg_advisory_xact_lock("
                "hashtext(:chave)"
                ")"
            ),
            {
                "chave":
                    chave,
            },
        )
    except OperationalError as erro:
        # 55P03: PostgreSQL lock_not_available.
        # Outros erros de banco devem continuar propagando.
        if getattr(erro.orig, "sqlstate", None) != "55P03":
            raise

        db.rollback()

        raise HTTPException(
            status_code=409,
            detail=(
                "A agenda esta sendo atualizada por outra "
                "solicitacao. Tente novamente."
            ),
        ) from erro


def verificar_disponibilidade_e_bloquear(
    db: Session,
    tenant_slug: str,
    profissional_nome: str,
    data_agendamento: date,
    horario: str,
):
    """
    Verifica se já existe um agendamento iniciado no mesmo horário.

    Esta correção resolve o erro funcional imediato e inclui a data na busca.
    A proteção definitiva contra concorrência será implementada posteriormente
    no PostgreSQL com uma restrição de integridade.
    """
    return (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug == tenant_slug,
            models.Agendamento.profissional == profissional_nome,
            models.Agendamento.data == data_agendamento,
            models.Agendamento.horario == horario,
        )
        .with_for_update()
        .first()
    )


def salvar_agendamento(
    db: Session,
    agendamento: models.Agendamento,
    *,
    commit: bool = True,
):
    try:
        db.add(agendamento)

        if commit:
            db.commit()
            db.refresh(agendamento)

        else:
            db.flush()

        return agendamento

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Este hor?rio acabou de ser reservado por outra pessoa.",
        )
