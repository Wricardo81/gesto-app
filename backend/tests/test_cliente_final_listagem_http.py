"""Contrato HTTP de Meus Agendamentos."""

from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from routers import cliente_final_auth_router as modulo
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)


ROTA = "/api/cliente-final/agendamentos"

RESERVA = {
    "id": 15,
    "codigo_publico": "RESERVA-A",
    "tenant_slug": "salao-a",
    "servico": "Corte",
    "profissional": "Profissional Teste",
    "data": "2026-12-10",
    "horario": "14:00",
    "status": "confirmado",
    "valor": 50.0,
}


@pytest.fixture
def ambiente(monkeypatch):
    app = FastAPI()
    app.include_router(modulo.router)

    db_ficticio = object()

    def fornecer_db():
        yield db_ficticio

    app.dependency_overrides[
        modulo.get_db_cliente_final
    ] = fornecer_db

    consulta = Mock(return_value=[RESERVA.copy()])

    monkeypatch.setattr(
        modulo,
        "listar_agendamentos_cliente_final",
        consulta,
    )

    with TestClient(app) as cliente:
        yield cliente, consulta, db_ficticio


def consultar(cliente, jwt="jwt-simulado", params=None):
    headers = {}

    if jwt is not None:
        headers["Authorization"] = f"Bearer {jwt}"

    return cliente.get(
        ROTA,
        headers=headers,
        params=params,
    )


def test_listagem_autenticada_retorna_200(ambiente):
    cliente, consulta, db = ambiente

    resposta = consultar(cliente)

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 1
    assert resposta.json()["agendamentos"] == [RESERVA]

    consulta.assert_called_once_with(
        db=db,
        token_sessao="jwt-simulado",
        tenant_slug=None,
        limite=20,
        deslocamento=0,
    )


def test_filtro_por_estabelecimento(ambiente):
    cliente, consulta, db = ambiente

    resposta = consultar(
        cliente,
        params={"tenant_slug": "salao-a"},
    )

    assert resposta.status_code == 200

    consulta.assert_called_once_with(
        db=db,
        token_sessao="jwt-simulado",
        tenant_slug="salao-a",
        limite=20,
        deslocamento=0,
    )


def test_sem_jwt_retorna_401(ambiente):
    cliente, consulta, _ = ambiente

    resposta = consultar(cliente, jwt=None)

    assert resposta.status_code == 401
    consulta.assert_not_called()


def test_jwt_invalido_retorna_401(ambiente):
    cliente, consulta, _ = ambiente

    consulta.side_effect = SessaoVinculoInvalida(
        "Sessao invalida."
    )

    resposta = consultar(
        cliente,
        jwt="jwt-invalido",
    )

    assert resposta.status_code == 401


def test_filtro_vazio_retorna_422(ambiente):
    cliente, consulta, _ = ambiente

    resposta = consultar(
        cliente,
        params={"tenant_slug": ""},
    )

    assert resposta.status_code == 422
    consulta.assert_not_called()


def test_conta_sem_reservas_retorna_lista_vazia(ambiente):
    cliente, consulta, _ = ambiente

    consulta.return_value = []

    resposta = consultar(cliente)

    assert resposta.status_code == 200
    assert resposta.json() == {
        "agendamentos": [],
        "total": 0,
    }


def test_resposta_nao_expoe_dados_sensiveis(ambiente):
    cliente, _, _ = ambiente

    resposta = consultar(cliente)

    assert resposta.status_code == 200

    reserva = resposta.json()["agendamentos"][0]

    assert set(reserva) == set(RESERVA)
    assert "telefone_cliente" not in reserva
    assert "observacao_interna" not in reserva
    assert "senha_hash" not in reserva
    assert "conta_cliente_id" not in reserva
