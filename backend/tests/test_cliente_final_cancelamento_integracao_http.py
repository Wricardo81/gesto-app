"""Cancelamento HTTP autenticado e sem notificacoes reais."""

import pytest
from sqlalchemy.orm import Session

from models import Agendamento, ContaClienteFinal
from routers import agendamento_router
from services import (
    push_notification_service,
    push_outbox_service,
)

from test_cliente_final_listagem_integracao_http import (
    ambiente,
    jwt,
)


ROTA = "/api/cliente-final/agendamentos"


@pytest.fixture
def cenario(ambiente, monkeypatch):
    cliente, engine = ambiente

    # Reutiliza politica real de status e prazo.
    # Apenas a consulta de configuracao e substituida,
    # pois a tabela de configuracao nao faz parte do
    # SQLite minimo utilizado nesses testes.
    monkeypatch.setattr(
        agendamento_router,
        "obter_configuracao_cancelamento",
        lambda db, tenant: 3,
    )

    chamadas_outbox = []

    def outbox_falsa(db, **kwargs):
        chamadas_outbox.append(kwargs)
        return None

    monkeypatch.setattr(
        push_outbox_service,
        "criar_ou_obter_evento_outbox",
        outbox_falsa,
    )

    monkeypatch.setattr(
        push_notification_service,
        "montar_payload_cancelamento_agendamento_admin",
        lambda reserva: "payload-simulado",
    )

    return cliente, engine, chamadas_outbox


def id_reserva(engine, codigo):
    with Session(engine) as db:
        return (
            db.query(Agendamento)
            .filter_by(codigo_publico=codigo)
            .one()
            .id
        )


def status_reserva(engine, codigo):
    with Session(engine) as db:
        return (
            db.query(Agendamento)
            .filter_by(codigo_publico=codigo)
            .one()
            .status
        )


def cancelar(
    cliente,
    identificador,
    *,
    token=None,
    tenant="salao-a",
    motivo="Solicitado pelo cliente",
):
    headers = {}

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    return cliente.put(
        f"{ROTA}/{identificador}/cancelar",
        headers=headers,
        params={"tenant_slug": tenant},
        json={"motivo_cancelamento": motivo},
    )


def test_cancelamento_autenticado_retorna_200(cenario):
    cliente, engine, outbox = cenario

    resposta = cancelar(
        cliente,
        id_reserva(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 200
    assert resposta.json()["status"] == "cancelado"
    assert status_reserva(engine, "RESERVA-A1") == "cancelado"
    assert len(outbox) == 1
    assert outbox[0]["commit"] is False


def test_outra_conta_nao_cancela_reserva(cenario):
    cliente, engine, outbox = cenario

    resposta = cancelar(
        cliente,
        id_reserva(engine, "RESERVA-B1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 404
    assert status_reserva(engine, "RESERVA-B1") == "confirmado"
    assert outbox == []


def test_reserva_sem_vinculo_retorna_404(cenario):
    cliente, engine, outbox = cenario

    resposta = cancelar(
        cliente,
        id_reserva(engine, "RESERVA-SEM-DONO"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 404
    assert status_reserva(engine, "RESERVA-SEM-DONO") == "confirmado"
    assert outbox == []


def test_tenant_incorreto_retorna_404(cenario):
    cliente, engine, outbox = cenario

    resposta = cancelar(
        cliente,
        id_reserva(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
        tenant="barbearia-b",
    )

    assert resposta.status_code == 404
    assert status_reserva(engine, "RESERVA-A1") == "confirmado"
    assert outbox == []


def test_sessao_ausente_e_invalida_retorna_401(cenario):
    cliente, engine, outbox = cenario
    identificador = id_reserva(engine, "RESERVA-A1")

    ausente = cancelar(cliente, identificador)
    invalida = cancelar(
        cliente,
        identificador,
        token="jwt-invalido",
    )

    assert ausente.status_code == 401
    assert invalida.status_code == 401
    assert status_reserva(engine, "RESERVA-A1") == "confirmado"
    assert outbox == []


def test_cancelamento_repetido_retorna_403(cenario):
    cliente, engine, outbox = cenario
    identificador = id_reserva(engine, "RESERVA-A1")
    token = jwt(engine, "cliente-a@example.com")

    primeira = cancelar(cliente, identificador, token=token)
    segunda = cancelar(cliente, identificador, token=token)

    assert primeira.status_code == 200
    assert segunda.status_code == 403
    assert len(outbox) == 1


def test_identificador_invalido_retorna_422(cenario):
    cliente, engine, outbox = cenario

    resposta = cancelar(
        cliente,
        0,
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 422
    assert outbox == []


def test_motivo_maior_que_limite_retorna_422(cenario):
    cliente, engine, outbox = cenario

    resposta = cancelar(
        cliente,
        id_reserva(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
        motivo="X" * 501,
    )

    assert resposta.status_code == 422
    assert status_reserva(engine, "RESERVA-A1") == "confirmado"
    assert outbox == []


def test_conta_desativada_nao_cancela(cenario):
    cliente, engine, outbox = cenario
    token = jwt(engine, "cliente-a@example.com")

    with Session(engine) as db:
        conta = (
            db.query(ContaClienteFinal)
            .filter_by(email="cliente-a@example.com")
            .one()
        )
        conta.ativo = False
        db.commit()

    resposta = cancelar(
        cliente,
        id_reserva(engine, "RESERVA-A1"),
        token=token,
    )

    assert resposta.status_code == 401
    assert status_reserva(engine, "RESERVA-A1") == "confirmado"
    assert outbox == []
