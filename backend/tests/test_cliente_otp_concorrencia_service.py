
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from services.cliente_otp_concorrencia_service import (
    adquirir_bloqueio_solicitacao_otp,
    calcular_chave_bloqueio_otp,
)


def sessao_ficticia(dialeto):
    db = Mock()
    db.get_bind.return_value = SimpleNamespace(
        dialect=SimpleNamespace(name=dialeto)
    )
    return db


def test_chave_deterministica():
    primeira = calcular_chave_bloqueio_otp(
        tenant_slug="tenant-a",
        telefone="5581999990001",
    )
    segunda = calcular_chave_bloqueio_otp(
        tenant_slug="tenant-a",
        telefone="5581999990001",
    )

    assert primeira == segunda
    assert -(2**63) <= primeira < 2**63


def test_tenants_diferentes_possuem_chaves_diferentes():
    primeira = calcular_chave_bloqueio_otp(
        tenant_slug="tenant-a",
        telefone="5581999990001",
    )
    segunda = calcular_chave_bloqueio_otp(
        tenant_slug="tenant-b",
        telefone="5581999990001",
    )

    assert primeira != segunda


def test_telefones_diferentes_possuem_chaves_diferentes():
    primeira = calcular_chave_bloqueio_otp(
        tenant_slug="tenant-a",
        telefone="5581999990001",
    )
    segunda = calcular_chave_bloqueio_otp(
        tenant_slug="tenant-a",
        telefone="5581999990002",
    )

    assert primeira != segunda


def test_contexto_invalido_rejeitado():
    with pytest.raises(ValueError):
        calcular_chave_bloqueio_otp(
            tenant_slug="",
            telefone="5581999990001",
        )


def test_postgresql_adquire_bloqueio_transacional():
    db = sessao_ficticia("postgresql")

    chave = adquirir_bloqueio_solicitacao_otp(
        db=db,
        tenant_slug="tenant-a",
        telefone="5581999990001",
    )

    db.execute.assert_called_once()

    argumentos = db.execute.call_args.args
    parametros = db.execute.call_args.args[1]

    assert "pg_advisory_xact_lock" in str(argumentos[0])
    assert parametros == {"lock_key": chave}
    assert "5581999990001" not in str(argumentos[0])


def test_sqlite_nao_finge_protecao_concorrente():
    db = sessao_ficticia("sqlite")

    with pytest.raises(
        RuntimeError,
        match="exige PostgreSQL",
    ):
        adquirir_bloqueio_solicitacao_otp(
            db=db,
            tenant_slug="tenant-a",
            telefone="5581999990001",
        )

    db.execute.assert_not_called()


def test_mysql_nao_finge_protecao_concorrente():
    db = sessao_ficticia("mysql")

    with pytest.raises(RuntimeError):
        adquirir_bloqueio_solicitacao_otp(
            db=db,
            tenant_slug="tenant-a",
            telefone="5581999990001",
        )

    db.execute.assert_not_called()
