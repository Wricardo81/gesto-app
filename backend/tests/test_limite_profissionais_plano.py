import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import os
import sys

sys.path.insert(0, os.environ["BITSAGENDA_TEST_BACKEND"])

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from database import Base
from services.profissional_service import (
    NovoProfissional,
    cadastrar_novo_profissional,
)

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

Session = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)

with Session() as db:
    empresa = models.Barbearia(
        slug="tenant-essencial-teste",
        nome="Empresa Essencial Teste",
        email="essencial@teste.com",
        senha_hash="hash-ficticio",
        plano_codigo="essencial",
        plano_nome="Plano Essencial",
        plano_ativo=True,
    )

    db.add(empresa)
    db.commit()

    for numero in (1, 2):
        cadastrar_novo_profissional(
            db,
            "tenant-essencial-teste",
            NovoProfissional(
                nome=f"Profissional {numero}"
            ),
        )

    quantidade_antes = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.barbearia_slug
            == "tenant-essencial-teste"
        )
        .count()
    )

    assert quantidade_antes == 2

    bloqueado = False

    try:
        cadastrar_novo_profissional(
            db,
            "tenant-essencial-teste",
            NovoProfissional(
                nome="Profissional 3"
            ),
        )
    except HTTPException as erro:
        bloqueado = erro.status_code in (402, 403, 409)

    db.expire_all()

    quantidade_depois = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.barbearia_slug
            == "tenant-essencial-teste"
        )
        .count()
    )

    assert bloqueado, (
        "Plano Essencial permitiu cadastrar "
        "o terceiro profissional."
    )

    assert quantidade_depois == 2, (
        "Limite ultrapassado: "
        f"{quantidade_depois} profissionais."
    )
"""


def test_essencial_bloqueia_terceiro_profissional():
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-teste-limite-profissionais-"
            "nao-utilizar-em-producao"
        ),
        "WHATSAPP_TRANSPORT_MODE": "fake",
        "EMAIL_TRANSPORT_MODE": "fake",
    })

    ambiente.pop("BITSAGENDA_TEST_DATABASE_URL", None)

    resultado = subprocess.run(
        [sys.executable, "-c", SCRIPT],
        cwd=str(BACKEND.parent),
        env=ambiente,
        capture_output=True,
        text=True,
        timeout=30,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\n" + resultado.stderr
    )
