import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from database import Base
from services.autorizacao_recursos_plano_service import (
    exigir_recurso_plano,
)
from services.recursos_plano_service import (
    RECURSO_COMISSOES_REPASSES,
)


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)

    with Session() as sessao:
        yield sessao

    engine.dispose()


@pytest.mark.parametrize(
    ("plano", "permitido"),
    [
        ("teste", False),
        ("essencial", False),
        ("profissional", True),
        ("empresa", True),
        ("mensal", False),
        ("trimestral", True),
        ("anual", True),
        ("desconhecido", False),
    ],
)
def test_autorizacao_recurso_conforme_plano_do_banco(
    db,
    plano,
    permitido,
):
    db.add(
        models.Barbearia(
            slug="tenant-recurso",
            nome="Empresa Teste",
            email="recurso@teste.local",
            senha_hash="hash-ficticio",
            plano_codigo=plano,
            plano_ativo=True,
        )
    )
    db.commit()

    if permitido:
        exigir_recurso_plano(
            db,
            "tenant-recurso",
            RECURSO_COMISSOES_REPASSES,
        )
        return

    with pytest.raises(HTTPException) as erro:
        exigir_recurso_plano(
            db,
            "tenant-recurso",
            RECURSO_COMISSOES_REPASSES,
        )

    assert erro.value.status_code == 403
    assert erro.value.detail["codigo"] == (
        "RECURSO_INDISPONIVEL_PLANO"
    )


def test_recurso_consulta_tenant_exato(db):
    db.add(
        models.Barbearia(
            slug="tenant-essencial",
            nome="Empresa Essencial",
            email="essencial@teste.local",
            senha_hash="hash-ficticio",
            plano_codigo="essencial",
            plano_ativo=True,
        )
    )

    db.add(
        models.Barbearia(
            slug="tenant-profissional",
            nome="Empresa Profissional",
            email="profissional@teste.local",
            senha_hash="hash-ficticio",
            plano_codigo="profissional",
            plano_ativo=True,
        )
    )

    db.commit()

    exigir_recurso_plano(
        db,
        "tenant-profissional",
        RECURSO_COMISSOES_REPASSES,
    )

    with pytest.raises(HTTPException) as erro:
        exigir_recurso_plano(
            db,
            "tenant-essencial",
            RECURSO_COMISSOES_REPASSES,
        )

    assert erro.value.status_code == 403


def test_empresa_inexistente_retorna_404(db):
    with pytest.raises(HTTPException) as erro:
        exigir_recurso_plano(
            db,
            "tenant-inexistente",
            RECURSO_COMISSOES_REPASSES,
        )

    assert erro.value.status_code == 404
