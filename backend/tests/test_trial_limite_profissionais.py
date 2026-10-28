import os
import subprocess
import sys
from pathlib import Path

import pytest


BACKEND = Path(__file__).resolve().parents[1]

SCRIPT = r"""
import os
import sys
from datetime import datetime, timedelta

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

codigo = os.environ["BITSAGENDA_TRIAL_PLANO"]
limite = int(os.environ["BITSAGENDA_TRIAL_LIMITE"])

engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

Session = sessionmaker(bind=engine)
Base.metadata.create_all(bind=engine)

slug = "tenant-trial-" + codigo

with Session() as db:
    empresa = models.Barbearia(
        slug=slug,
        nome="Empresa Teste Trial",
        email=codigo + "@trial.test",
        senha_hash="hash-ficticio",
        plano_codigo=codigo,
        plano_nome=codigo.capitalize(),
        plano_ativo=True,
        status_assinatura="trial",
        status_pagamento="trial",
        periodo_trial_ate=(
            datetime.utcnow() + timedelta(days=7)
        ),
    )

    db.add(empresa)
    db.commit()

    def contar():
        db.expire_all()
        return (
            db.query(models.Profissional)
            .filter(
                models.Profissional.barbearia_slug == slug
            )
            .count()
        )

    for numero in range(1, limite + 1):
        cadastrar_novo_profissional(
            db,
            slug,
            NovoProfissional(
                nome=f"Profissional {numero}"
            ),
        )

        assert contar() == numero

    assert contar() == limite

    try:
        cadastrar_novo_profissional(
            db,
            slug,
            NovoProfissional(
                nome="Profissional excedente"
            ),
        )

    except HTTPException as erro:
        assert erro.status_code == 403
        assert isinstance(erro.detail, dict)

        assert erro.detail["codigo"] == (
            "LIMITE_PROFISSIONAIS_PLANO"
        )
        assert erro.detail["plano"] == codigo
        assert erro.detail["limite"] == limite
        assert erro.detail["utilizado"] == limite

    else:
        raise AssertionError(
            "Plano permitiu profissional excedente."
        )

    assert contar() == limite

print(
    f"OK: trial {codigo}, limite {limite}, "
    "excedente bloqueado sem persistencia."
)
"""


@pytest.mark.parametrize(
    ("codigo", "limite"),
    [
        ("teste", 2),
        ("profissional", 8),
    ],
)
def test_trial_respeita_limite_do_plano(codigo, limite):
    ambiente = os.environ.copy()

    ambiente.update({
        "BITSAGENDA_TEST_BACKEND": str(BACKEND),
        "BITSAGENDA_TRIAL_PLANO": codigo,
        "BITSAGENDA_TRIAL_LIMITE": str(limite),
        "APP_ENV": "development",
        "DATABASE_URL": "sqlite://",
        "DATABASE_DIRECT_URL": "sqlite://",
        "JWT_SECRET_KEY": (
            "bitsagenda-test-only-trial-profissionais-"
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
        check=False,
    )

    assert resultado.returncode == 0, (
        resultado.stdout + "\\n" + resultado.stderr
    )
