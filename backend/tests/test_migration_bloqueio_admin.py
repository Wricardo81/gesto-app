import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from sqlalchemy import Boolean


MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "versions"
    / "f22a10b2026k_adiciona_bloqueio_admin_barbearias.py"
)


def carregar_migration():
    spec = importlib.util.spec_from_file_location(
        "migration_bloqueio_admin_teste",
        MIGRATION,
    )

    assert spec is not None
    assert spec.loader is not None

    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)

    return modulo


def preparar_upgrade(
    monkeypatch,
    *,
    dialect="postgresql",
    tabela_existe=True,
    coluna_existe=False,
):
    modulo = carregar_migration()

    bind = SimpleNamespace(
        dialect=SimpleNamespace(name=dialect)
    )

    inspector = Mock()
    inspector.has_table.return_value = tabela_existe
    inspector.get_columns.return_value = (
        [{"name": "acesso_bloqueado_admin"}]
        if coluna_existe
        else [{"name": "id"}, {"name": "plano_ativo"}]
    )

    add_column = Mock()

    monkeypatch.setattr(
        modulo.op,
        "get_bind",
        lambda: bind,
    )

    monkeypatch.setattr(
        modulo.sa,
        "inspect",
        lambda _: inspector,
    )

    monkeypatch.setattr(
        modulo.op,
        "add_column",
        add_column,
    )

    return modulo, inspector, add_column


def test_migration_exige_postgresql(monkeypatch):
    modulo, _, add_column = preparar_upgrade(
        monkeypatch,
        dialect="sqlite",
    )

    with pytest.raises(RuntimeError, match="PostgreSQL"):
        modulo.upgrade()

    add_column.assert_not_called()


def test_migration_exige_tabela(monkeypatch):
    modulo, inspector, add_column = preparar_upgrade(
        monkeypatch,
        tabela_existe=False,
    )

    with pytest.raises(RuntimeError, match="nao encontrada"):
        modulo.upgrade()

    inspector.has_table.assert_called_once_with(
        "barbearias",
        schema="public",
    )

    add_column.assert_not_called()


def test_migration_nao_duplica_coluna(monkeypatch):
    modulo, _, add_column = preparar_upgrade(
        monkeypatch,
        coluna_existe=True,
    )

    with pytest.raises(RuntimeError, match="ja existe"):
        modulo.upgrade()

    add_column.assert_not_called()


def test_migration_preserva_nulo_historico(monkeypatch):
    modulo, inspector, add_column = preparar_upgrade(
        monkeypatch,
    )

    modulo.upgrade()

    inspector.get_columns.assert_called_once_with(
        "barbearias",
        schema="public",
    )

    add_column.assert_called_once()

    args, kwargs = add_column.call_args

    assert args[0] == "barbearias"
    assert kwargs == {"schema": "public"}

    coluna = args[1]

    assert coluna.name == "acesso_bloqueado_admin"
    assert isinstance(coluna.type, Boolean)
    assert coluna.nullable is True
    assert coluna.server_default is None


def test_migration_nao_executa_backfill(monkeypatch):
    modulo, _, add_column = preparar_upgrade(
        monkeypatch,
    )

    executar_sql = Mock()

    monkeypatch.setattr(
        modulo.op,
        "execute",
        executar_sql,
    )

    modulo.upgrade()

    add_column.assert_called_once()
    executar_sql.assert_not_called()


def test_downgrade_destrutivo_bloqueado():
    modulo = carregar_migration()

    with pytest.raises(
        RuntimeError,
        match="Downgrade",
    ):
        modulo.downgrade()
