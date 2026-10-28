import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import models
from services.profissional_service import (
    NovoProfissional,
    cadastrar_novo_profissional,
)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    models.Base.metadata.create_all(
        engine,
        tables=[
            models.Barbearia.__table__,
            models.Profissional.__table__,
        ],
    )

    try:
        with Session(engine) as sessao:
            sessao.add_all([
                models.Barbearia(slug="tenant-a", plano_codigo="empresa"),
                models.Barbearia(slug="tenant-b", plano_codigo="empresa"),
            ])
            sessao.commit()
            yield sessao
    finally:
        engine.dispose()


def cadastrar(db, tenant, nome):
    return cadastrar_novo_profissional(
        db,
        tenant,
        NovoProfissional(nome=nome),
    )


def test_rejeita_nome_exatamente_duplicado(db):
    cadastrar(db, "tenant-a", "Joao Silva")

    with pytest.raises(HTTPException) as captura:
        cadastrar(db, "tenant-a", "Joao Silva")

    assert captura.value.status_code == 409
    assert db.query(models.Profissional).count() == 1


def test_rejeita_nome_com_espacos_e_caixa_diferentes(db):
    cadastrar(db, "tenant-a", "Joao Silva")

    with pytest.raises(HTTPException) as captura:
        cadastrar(db, "tenant-a", "  joao silva  ")

    assert captura.value.status_code == 409
    assert db.query(models.Profissional).count() == 1


def test_permite_mesmo_nome_em_tenants_diferentes(db):
    cadastrar(db, "tenant-a", "Joao Silva")
    cadastrar(db, "tenant-b", "Joao Silva")

    assert db.query(models.Profissional).count() == 2


def test_rejeita_nome_vazio(db):
    with pytest.raises((HTTPException, ValueError)) as captura:
        cadastrar(db, "tenant-a", "   ")

    if isinstance(captura.value, HTTPException):
        assert captura.value.status_code == 422

    assert db.query(models.Profissional).count() == 0


def test_normaliza_espacos_externos_ao_salvar(db):
    resultado = cadastrar(
        db,
        "tenant-a",
        "  Maria Souza  ",
    )

    profissional = db.get(
        models.Profissional,
        resultado["id"],
    )

    assert profissional is not None
    assert profissional.nome == "Maria Souza"