"""HTTP de reagendamento: JWT real, SQLite e isolamento."""

from datetime import date, timedelta
from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import Agendamento, ContaClienteFinal
from routers import agendamento_router
from services import (
    agendamento_service,
    push_notification_service,
    push_outbox_service,
)
import services.reagendamento_conta_cliente_final_service as modulo

from test_cliente_final_listagem_integracao_http import (
    ambiente,
    jwt,
)


ROTA = "/api/cliente-final/agendamentos"
DATA_NOVA = (date.today() + timedelta(days=20)).isoformat()
HORARIO_NOVO = "15:00"


@pytest.fixture
def cenario(ambiente, monkeypatch):
    cliente, engine = ambiente

    monkeypatch.setattr(
        modulo,
        "validar_estabelecimento_para_reagendamento",
        lambda db, tenant: None,
    )
    monkeypatch.setattr(
        agendamento_router,
        "obter_configuracao_cancelamento",
        lambda db, tenant: 3,
    )

    def atualizar_reserva(
        *, db, tenant_slug, agendamento,
        nova_data, novo_horario, commit=True
    ):
        assert commit is False
        assert tenant_slug == agendamento.barbearia_slug

        agendamento.data = date.fromisoformat(nova_data)
        agendamento.horario = novo_horario
        db.flush()
        return agendamento

    reagendar = Mock(side_effect=atualizar_reserva)

    monkeypatch.setattr(
        agendamento_service,
        "reagendar_agendamento_existente",
        reagendar,
    )

    outbox = Mock(return_value=None)

    monkeypatch.setattr(
        push_outbox_service,
        "criar_ou_obter_evento_outbox",
        outbox,
    )
    monkeypatch.setattr(
        push_notification_service,
        "montar_payload_reagendamento_agendamento_admin",
        lambda **kwargs: "payload-ficticio",
    )

    return cliente, engine, reagendar, outbox


def reserva_id(engine, codigo):
    with Session(engine) as db:
        return (
            db.query(Agendamento)
            .filter_by(codigo_publico=codigo)
            .one()
            .id
        )


def estado(engine, codigo):
    with Session(engine) as db:
        reserva = (
            db.query(Agendamento)
            .filter_by(codigo_publico=codigo)
            .one()
        )
        return reserva.data.isoformat(), reserva.horario


def enviar(
    cliente, identificador, *,
    token=None,
    tenant="salao-a",
    data=DATA_NOVA,
    horario=HORARIO_NOVO,
):
    headers = {}

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    return cliente.put(
        f"{ROTA}/{identificador}/reagendar",
        params={"tenant_slug": tenant},
        headers=headers,
        json={"data": data, "horario": horario},
    )


def test_reagendamento_autenticado_retorna_200(cenario):
    cliente, engine, reagendar, outbox = cenario

    resposta = enviar(
        cliente,
        reserva_id(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 200, resposta.text
    assert resposta.json()["data"] == DATA_NOVA
    assert resposta.json()["horario"] == HORARIO_NOVO
    assert estado(engine, "RESERVA-A1") == (
        DATA_NOVA, HORARIO_NOVO
    )

    reagendar.assert_called_once()
    outbox.assert_called_once()
    assert outbox.call_args.kwargs["commit"] is False
    assert outbox.call_args.kwargs["evento"] == (
        "reagendamento_agendamento"
    )


def test_outra_conta_nao_reagenda(cenario):
    cliente, engine, reagendar, outbox = cenario

    resposta = enviar(
        cliente,
        reserva_id(engine, "RESERVA-B1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 404
    assert estado(engine, "RESERVA-B1") == (
        (date.today() + timedelta(days=12)).isoformat(), "14:00"
    )
    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_reserva_sem_vinculo_retorna_404(cenario):
    cliente, engine, reagendar, outbox = cenario

    resposta = enviar(
        cliente,
        reserva_id(engine, "RESERVA-SEM-DONO"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 404
    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_tenant_incorreto_retorna_404(cenario):
    cliente, engine, reagendar, outbox = cenario

    resposta = enviar(
        cliente,
        reserva_id(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
        tenant="barbearia-b",
    )

    assert resposta.status_code == 404
    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_jwt_ausente_e_invalido_retorna_401(cenario):
    cliente, engine, reagendar, outbox = cenario
    identificador = reserva_id(engine, "RESERVA-A1")

    ausente = enviar(cliente, identificador)
    invalido = enviar(
        cliente, identificador, token="jwt-invalido"
    )

    assert ausente.status_code == 401
    assert invalido.status_code == 401
    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_conflito_de_disponibilidade_retorna_409(cenario):
    cliente, engine, reagendar, outbox = cenario

    reagendar.side_effect = HTTPException(
        status_code=409,
        detail="Horario indisponivel.",
    )

    resposta = enviar(
        cliente,
        reserva_id(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 409
    assert estado(engine, "RESERVA-A1") == (
        (date.today() + timedelta(days=10)).isoformat(), "14:00"
    )
    outbox.assert_not_called()


def test_dados_invalidos_retornam_422(cenario):
    cliente, engine, reagendar, outbox = cenario
    identificador = reserva_id(engine, "RESERVA-A1")
    token = jwt(engine, "cliente-a@example.com")

    respostas = [
        enviar(cliente, 0, token=token),
        enviar(cliente, identificador, token=token, data=""),
        enviar(cliente, identificador, token=token, horario=""),
        enviar(
            cliente, identificador, token=token,
            data="2026-12-201",
        ),
    ]

    assert all(r.status_code == 422 for r in respostas)
    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_conta_desativada_retorna_401(cenario):
    cliente, engine, reagendar, outbox = cenario
    token = jwt(engine, "cliente-a@example.com")

    with Session(engine) as db:
        conta = (
            db.query(ContaClienteFinal)
            .filter_by(email="cliente-a@example.com")
            .one()
        )
        conta.ativo = False
        db.commit()

    resposta = enviar(
        cliente,
        reserva_id(engine, "RESERVA-A1"),
        token=token,
    )

    assert resposta.status_code == 401
    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_falha_outbox_desfaz_reagendamento(cenario):
    cliente, engine, reagendar, outbox = cenario

    outbox.side_effect = RuntimeError("Falha simulada")

    with pytest.raises(RuntimeError, match="Falha simulada"):
        enviar(
            cliente,
            reserva_id(engine, "RESERVA-A1"),
            token=jwt(engine, "cliente-a@example.com"),
        )

    assert estado(engine, "RESERVA-A1") == (
        (date.today() + timedelta(days=10)).isoformat(), "14:00"
    )


def test_cliente_pode_reagendar_reserva_em_outro_tenant(
    cenario,
):
    cliente, engine, reagendar, outbox = cenario

    resposta = enviar(
        cliente,
        reserva_id(engine, "RESERVA-A2"),
        token=jwt(engine, "cliente-a@example.com"),
        tenant="barbearia-b",
    )

    assert resposta.status_code == 200, resposta.text
    assert estado(engine, "RESERVA-A2") == (
        DATA_NOVA, HORARIO_NOVO
    )
    assert outbox.call_count == 1
