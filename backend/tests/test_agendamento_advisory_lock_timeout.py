from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import OperationalError

from repositories.agendamento_repository import (
    bloquear_agenda_profissional_dia,
)


class ErroPostgres(Exception):
    def __init__(self, sqlstate):
        super().__init__("erro PostgreSQL simulado")
        self.sqlstate = sqlstate


def criar_sessao(dialeto="postgresql"):
    db = MagicMock()
    db.get_bind.return_value = SimpleNamespace(
        dialect=SimpleNamespace(name=dialeto)
    )
    return db


def executar_bloqueio(db):
    bloquear_agenda_profissional_dia(
        db=db,
        tenant_slug="tenant-teste",
        profissional_nome="Profissional Teste",
        data_agendamento=date(2026, 11, 21),
    )


def test_timeout_advisory_lock_retorna_409_e_rollback():
    db = criar_sessao()

    db.execute.side_effect = OperationalError(
        "SELECT pg_advisory_xact_lock(...)",
        {},
        ErroPostgres("55P03"),
    )

    with pytest.raises(HTTPException) as captura:
        executar_bloqueio(db)

    assert captura.value.status_code == 409
    assert "Tente novamente" in captura.value.detail
    db.rollback.assert_called_once()
    db.execute.assert_called_once()


def test_erro_operacional_diferente_nao_vira_409():
    db = criar_sessao()

    db.execute.side_effect = OperationalError(
        "SELECT pg_advisory_xact_lock(...)",
        {},
        ErroPostgres("08006"),
    )

    with pytest.raises(OperationalError):
        executar_bloqueio(db)

    db.rollback.assert_not_called()


def test_advisory_lock_postgresql_sem_erro():
    db = criar_sessao()

    executar_bloqueio(db)

    db.execute.assert_called_once()
    db.rollback.assert_not_called()


def test_advisory_lock_sqlite_permanece_noop():
    db = criar_sessao("sqlite")

    executar_bloqueio(db)

    db.execute.assert_not_called()
    db.rollback.assert_not_called()


def _chave_lock_por_identidade(
    profissional_id,
    profissional_nome,
    tenant_slug="tenant-teste",
):
    db = criar_sessao()

    bloquear_agenda_profissional_dia(
        db=db,
        tenant_slug=tenant_slug,
        profissional_nome=profissional_nome,
        profissional_id=profissional_id,
        data_agendamento=date(2026, 11, 21),
    )

    db.execute.assert_called_once()

    argumentos = db.execute.call_args.args[1]

    return argumentos["chave"]


def test_lock_id_estavel_apos_renomeacao():
    chave_antes = _chave_lock_por_identidade(
        17,
        "Ana",
    )

    chave_depois = _chave_lock_por_identidade(
        17,
        "Ana Silva",
    )

    assert chave_antes == chave_depois


def test_lock_ids_diferentes_produzem_chaves_diferentes():
    chave_ana = _chave_lock_por_identidade(
        17,
        "Ana",
    )

    chave_beatriz = _chave_lock_por_identidade(
        18,
        "Ana",
    )

    assert chave_ana != chave_beatriz


def test_lock_legado_sem_id_preserva_chave_por_nome():
    db = criar_sessao()

    bloquear_agenda_profissional_dia(
        db=db,
        tenant_slug="tenant-teste",
        profissional_nome="Profissional Teste",
        data_agendamento=date(2026, 11, 21),
    )

    db.execute.assert_called_once()

    argumentos = db.execute.call_args.args[1]

    assert argumentos["chave"] == (
        "tenant-teste|Profissional Teste|2026-11-21"
    )
