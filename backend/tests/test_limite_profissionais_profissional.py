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
    for slug, codigo, email in (
        (
            "tenant-profissional-teste",
            "profissional",
            "profissional@teste.com",
        ),
        (
            "tenant-outro-teste",
            "essencial",
            "outro@teste.com",
        ),
    ):
        db.add(
            models.Barbearia(
                slug=slug,
                nome=slug,
                email=email,
                senha_hash="hash-ficticio",
                plano_codigo=codigo,
                plano_nome=f"Plano {codigo}",
                plano_ativo=True,
            )
        )

    db.commit()

    # O outro estabelecimento nao pode consumir vagas
    # do plano Profissional.
    cadastrar_novo_profissional(
        db,
        "tenant-outro-teste",
        NovoProfissional(nome="Outro Profissional"),
    )

    for numero in range(1, 9):
        cadastrar_novo_profissional(
            db,
            "tenant-profissional-teste",
            NovoProfissional(
                nome=f"Profissional {numero}"
            ),
        )

    def contar(slug):
        db.expire_all()
        return (
            db.query(models.Profissional)
            .filter(
                models.Profissional.barbearia_slug == slug
            )
            .count()
        )

    assert contar("tenant-profissional-teste") == 8
    assert contar("tenant-outro-teste") == 1

    bloqueado = False

    try:
        cadastrar_novo_profissional(
            db,
            "tenant-profissional-teste",
            NovoProfissional(nome="Profissional 9"),
        )
    except HTTPException as erro:
        bloqueado = erro.status_code in (402, 403, 409)

    quantidade_final = contar("tenant-profissional-teste")

    assert bloqueado, (
        "Plano Profissional permitiu cadastrar "
        "o nono profissional."
    )

    assert quantidade_final == 8, (
        "Limite ultrapassado: "
        f"{quantidade_final} profissionais."
    )

    assert contar("tenant-outro-teste") == 1, (
        "O outro tenant foi alterado indevidamente."
    )
"""


def test_profissional_bloqueia_nono_profissional():
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-limite-profissional-"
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
