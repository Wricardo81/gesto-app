"""
Testes HTTP de privacidade dos agendamentos publicos.

Todos os registros sao ficticios e armazenados
exclusivamente em SQLite em memoria.
"""

from datetime import date

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from main import app
from routers import agendamento_router


@pytest.fixture()
def ambiente_privacidade_cliente():

    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    tabelas = [
        models.ConfiguracaoAgenda.__table__,
        models.Agendamento.__table__,
        models.AvaliacaoAtendimento.__table__,
    ]

    for tabela in tabelas:
        tabela.create(
            bind=engine,
            checkfirst=True,
        )

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    def override_get_db():
        db = Session()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[
        agendamento_router.get_db
    ] = override_get_db

    db = Session()

    try:
        agendamento = models.Agendamento(
            id=99001,
            codigo_publico=(
                "codigo-ficticio-privacidade-99001"
            ),
            barbearia_slug="tenant-privacidade",
            cliente_nome="Cliente Ficticio Privacidade",
            telefone_cliente="81999990001",
            servico="Corte Teste",
            profissional="Profissional Teste",
            data=date(2026, 11, 20),
            horario="10:00",
            valor=55.0,
            status="confirmado",
        )

        db.add(agendamento)
        db.commit()

    finally:
        db.close()

    client = TestClient(app)

    try:
        yield client

    finally:
        app.dependency_overrides.pop(
            agendamento_router.get_db,
            None,
        )

        client.close()
        engine.dispose()


def test_telefone_sem_autorizacao_nao_expoe_historico(
    ambiente_privacidade_cliente,
):
    client = ambiente_privacidade_cliente

    resposta = client.get(
        "/api/tenant-privacidade/agendamentos/publico",
        params={
            "telefone": "81999990001",
        },
    )

    assert resposta.status_code in (401, 403), (
        "FALHA DE PRIVACIDADE: consulta somente "
        "por telefone deve exigir autorizacao. "
        f"HTTP recebido: {resposta.status_code}."
    )

    corpo = resposta.text

    assert "codigo-ficticio-privacidade-99001" not in corpo
    assert "Cliente Ficticio Privacidade" not in corpo
