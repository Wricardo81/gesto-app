from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from services.profissional_service import (
    NovoProfissional,
    cadastrar_novo_profissional,
)


class ErroPostgres(Exception):
    def __init__(self, codigo, constraint_name=None):
        super().__init__("erro PostgreSQL simulado")
        self.sqlstate = codigo
        self.diag = SimpleNamespace(
            constraint_name=constraint_name
        )


def criar_sessao_com_erro(codigo, constraint_name=None):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    db.query.return_value.filter.return_value.with_for_update.return_value.first.return_value = SimpleNamespace(plano_codigo="empresa")

    db.commit.side_effect = IntegrityError(
        "INSERT INTO profissionais (...) VALUES (...)",
        {},
        ErroPostgres(codigo, constraint_name),
    )

    return db


def cadastrar(db):
    return cadastrar_novo_profissional(
        db,
        "tenant-a",
        NovoProfissional(nome="Joao Silva"),
    )


def test_indice_de_nome_duplicado_retorna_409_e_rollback():
    db = criar_sessao_com_erro(
        "23505",
        "uq_profissionais_tenant_nome_normalizado",
    )

    with pytest.raises(HTTPException) as captura:
        cadastrar(db)

    assert captura.value.status_code == 409
    db.rollback.assert_called_once()
    db.commit.assert_called_once()


def test_outra_integridade_nao_vira_conflito_de_nome():
    db = criar_sessao_com_erro(
        "23503",
        "fk_profissionais_exemplo",
    )

    with pytest.raises(IntegrityError):
        cadastrar(db)

    db.rollback.assert_called_once()


def test_outro_indice_unico_nao_vira_conflito_de_nome():
    db = criar_sessao_com_erro(
        "23505",
        "outra_restricao_unica",
    )

    with pytest.raises(IntegrityError):
        cadastrar(db)

    db.rollback.assert_called_once()
