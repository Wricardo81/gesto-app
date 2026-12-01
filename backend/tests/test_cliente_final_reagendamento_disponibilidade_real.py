"""Reagendamento autenticado com disponibilidade real."""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from models import (
    Agendamento,
    ContaClienteFinal,
    VinculoContaAgendamento,
)
from routers import cliente_final_auth_router
from security import gerar_hash_senha
from services import (
    push_notification_service,
    push_outbox_service,
)
from services.login_cliente_final_service import (
    autenticar_cliente_final,
)

from test_http_booking_publico import ambiente_booking_publico


SENHA = "SenhaSegura2026!"
TENANT = "tenant-booking"


@pytest.fixture
def cenario(ambiente_booking_publico, monkeypatch):
    dados = ambiente_booking_publico
    Session = dados["Session"]
    data_alvo = dados["data"]

    # Mesmo SQLite local da suite de disponibilidade.
    engine = Session.kw["bind"]

    ContaClienteFinal.__table__.create(
        bind=engine,
        checkfirst=True,
    )
    VinculoContaAgendamento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    agora = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    with Session() as db:
        contas = []

        for email in ("a@example.com", "b@example.com"):
            conta = ContaClienteFinal(
                nome="Cliente Teste",
                email=email,
                senha_hash=gerar_hash_senha(SENHA),
                email_confirmado_em=agora,
                ativo=True,
                criado_em=agora,
                atualizado_em=agora,
            )

            db.add(conta)
            db.flush()
            contas.append(conta.id)

        reserva = Agendamento(
            codigo_publico="reserva-conta-autenticada",
            barbearia_slug=TENANT,
            cliente_nome="Cliente A",
            telefone_cliente="81999999999",
            servico="Corte",
            profissional="Ana",
            data=data_alvo,
            horario="09:00",
            status="confirmado",
            valor=50,
        )

        db.add(reserva)
        db.flush()

        reserva_id = reserva.id

        db.add(
            VinculoContaAgendamento(
                conta_cliente_id=contas[0],
                agendamento_id=reserva_id,
                origem_comprovacao="credencial_individual",
                vinculado_em=agora,
            )
        )

        db.commit()

    def fornecer_db():
        with Session() as db:
            yield db

    app = FastAPI()
    app.include_router(cliente_final_auth_router.router)

    app.dependency_overrides[
        cliente_final_auth_router.get_db_cliente_final
    ] = fornecer_db

    # Nao substituir o servico real de reagendamento.
    # Apenas evitar efeitos externos de notificacao.
    eventos = []

    def registrar_outbox(db, **kwargs):
        eventos.append(kwargs)
        return None

    monkeypatch.setattr(
        push_outbox_service,
        "criar_ou_obter_evento_outbox",
        registrar_outbox,
    )

    monkeypatch.setattr(
        push_notification_service,
        "montar_payload_reagendamento_agendamento_admin",
        lambda **kwargs: "payload-de-teste",
    )

    with TestClient(app) as cliente:
        yield {
            "cliente": cliente,
            "Session": Session,
            "data": data_alvo,
            "reserva_id": reserva_id,
            "eventos": eventos,
        }


def token(Session, email):
    with Session() as db:
        return autenticar_cliente_final(
            db=db,
            email=email,
            senha=SENHA,
        )["access_token"]


def enviar(
    cenario,
    *,
    email="a@example.com",
    data,
    horario,
):
    return cenario["cliente"].put(
        (
            "/api/cliente-final/agendamentos/"
            f"{cenario['reserva_id']}/reagendar"
        ),
        params={"tenant_slug": TENANT},
        headers={
            "Authorization": (
                "Bearer "
                + token(cenario["Session"], email)
            )
        },
        json={
            "data": data.isoformat(),
            "horario": horario,
        },
    )


def estado(cenario):
    with cenario["Session"]() as db:
        reserva = db.get(
            Agendamento,
            cenario["reserva_id"],
        )

        return {
            "id": reserva.id,
            "codigo": reserva.codigo_publico,
            "data": reserva.data,
            "horario": reserva.horario,
            "status": reserva.status,
        }


def test_horario_livre_reagenda_com_servico_real(cenario):
    nova_data = cenario["data"] + timedelta(days=1)

    resposta = enviar(
        cenario,
        data=nova_data,
        horario="10:00",
    )

    assert resposta.status_code == 200, resposta.text

    atual = estado(cenario)

    assert atual["id"] == cenario["reserva_id"]
    assert atual["codigo"] == "reserva-conta-autenticada"
    assert atual["data"] == nova_data
    assert atual["horario"] == "10:00"
    assert len(cenario["eventos"]) == 1
    assert cenario["eventos"][0]["commit"] is False


def test_horario_ocupado_retorna_409_sem_alterar_reserva(
    cenario,
):
    with cenario["Session"]() as db:
        db.add(
            Agendamento(
                codigo_publico="reserva-concorrente",
                barbearia_slug=TENANT,
                cliente_nome="Outro Cliente",
                telefone_cliente="81988888888",
                servico="Corte",
                profissional="Ana",
                data=cenario["data"],
                horario="10:00",
                status="confirmado",
                valor=50,
            )
        )
        db.commit()

    antes = estado(cenario)

    resposta = enviar(
        cenario,
        data=cenario["data"],
        horario="10:00",
    )

    assert resposta.status_code == 409, resposta.text
    assert estado(cenario) == antes
    assert cenario["eventos"] == []


def test_outra_conta_nao_reagenda_reserva(cenario):
    antes = estado(cenario)

    resposta = enviar(
        cenario,
        email="b@example.com",
        data=cenario["data"] + timedelta(days=1),
        horario="10:00",
    )

    assert resposta.status_code == 404, resposta.text
    assert estado(cenario) == antes
    assert cenario["eventos"] == []



def test_mesma_data_e_horario_retorna_422(cenario):
    antes = estado(cenario)

    resposta = enviar(
        cenario,
        data=cenario["data"],
        horario="09:00",
    )

    assert resposta.status_code == 422, resposta.text
    assert estado(cenario) == antes
    assert cenario["eventos"] == []


def test_horario_fora_do_expediente_retorna_409(cenario):
    antes = estado(cenario)

    resposta = enviar(
        cenario,
        data=cenario["data"] + timedelta(days=1),
        horario="13:00",
    )

    assert resposta.status_code == 409, resposta.text
    assert estado(cenario) == antes
    assert cenario["eventos"] == []


def test_reagendamento_invalida_confirmacao_anterior(cenario):
    with cenario["Session"]() as db:
        reserva = db.get(
            Agendamento,
            cenario["reserva_id"],
        )

        reserva.confirmado_cliente_em = datetime.now(
            timezone.utc
        ).replace(tzinfo=None)
        reserva.confirmacao_cliente_origem = "publico"

        db.commit()

    nova_data = cenario["data"] + timedelta(days=1)

    resposta = enviar(
        cenario,
        data=nova_data,
        horario="10:00",
    )

    assert resposta.status_code == 200, resposta.text

    with cenario["Session"]() as db:
        reserva = db.get(
            Agendamento,
            cenario["reserva_id"],
        )

        assert reserva.confirmado_cliente_em is None
        assert reserva.confirmacao_cliente_origem is None
        assert reserva.data == nova_data
        assert reserva.horario == "10:00"

    assert len(cenario["eventos"]) == 1
