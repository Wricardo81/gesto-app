from sqlalchemy import Boolean

import models


def test_coluna_bloqueio_admin_existe():
    tabela = models.Barbearia.__table__

    assert tabela.name == "barbearias"
    assert "acesso_bloqueado_admin" in tabela.columns


def test_coluna_admin_aceita_nulo_legado():
    coluna = models.Barbearia.__table__.columns[
        "acesso_bloqueado_admin"
    ]

    assert isinstance(coluna.type, Boolean)
    assert coluna.nullable is True


def test_coluna_admin_tem_default_python_false():
    coluna = models.Barbearia.__table__.columns[
        "acesso_bloqueado_admin"
    ]

    assert coluna.default is not None
    assert coluna.default.is_scalar
    assert coluna.default.arg is False


def test_coluna_admin_nao_tem_default_no_banco():
    coluna = models.Barbearia.__table__.columns[
        "acesso_bloqueado_admin"
    ]

    # Registros historicos devem permanecer NULL na migration.
    assert coluna.server_default is None
