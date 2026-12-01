"""Reagendamento autenticado com banco isolado e mocks seguros."""

from datetime import date
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from models import Agendamento
from services import (
    agendamento_service,
    push_notification_service,
    push_outbox_service,
)
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)
from services.reagendamento_conta_cliente_final_service import (
    ReagendamentoClienteNaoEncontrado,
    ReagendamentoClienteNaoPermitido,
    reagendar_agendamento_conta_cliente_final,
)
import services.reagendamento_conta_cliente_final_service as modulo

from test_cancelamento_conta_cliente_final_service import (
    ambiente,
    jwt,
)


@pytest.fixture
def cenario(ambiente, monkeypatch):
    db, reservas, _ = ambiente

    # Testa a camada de autorizacao/transacao.
    # A disponibilidade real sera testada separadamente.
    monkeypatch.setattr(
        modulo,
        "validar_estabelecimento_para_reagendamento",
        lambda db, tenant: None,
    )

    def reagendar_falso(
        *,
        db,
        tenant_slug,
        agendamento,
        nova_data,
        novo_horario,
        commit=True,
    ):
        assert commit is False
        agendamento.data = date.fromisoformat(nova_data)
        agendamento.horario = novo_horario
        db.flush()
        return agendamento

    reagendar_mock = Mock(side_effect=reagendar_falso)

    monkeypatch.setattr(
        agendamento_service,
        "reagendar_agendamento_existente",
        reagendar_mock,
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
        lambda **kwargs: "payload-teste",
    )

    return db, reservas, reagendar_mock, outbox


def executar(
    db,
    reservas,
    *,
    codigo="RESERVA-A",
    email="a@example.com",
    tenant="salao-a",
    token=None,
    nova_data="2027-12-15",
    novo_horario="15:00",
):
    return reagendar_agendamento_conta_cliente_final(
        db=db,
        token_sessao=token if token is not None else jwt(db, email),
        tenant_slug=tenant,
        agendamento_id=reservas[codigo],
        nova_data=nova_data,
        novo_horario=novo_horario,
    )


def ler_reserva(db, identificador):
    db.expire_all()
    return db.get(Agendamento, identificador)


def test_reagendamento_autorizado_atualiza_reserva(cenario):
    db, reservas, reagendar, outbox = cenario

    resultado = executar(db, reservas)

    assert resultado["data"] == "2027-12-15"
    assert resultado["horario"] == "15:00"
    assert ler_reserva(
        db, reservas["RESERVA-A"]
    ).data == date(2027, 12, 15)
    reagendar.assert_called_once()
    outbox.assert_called_once()
    assert outbox.call_args.kwargs["commit"] is False
    assert outbox.call_args.kwargs["evento"] == (
        "reagendamento_agendamento"
    )


def test_outra_conta_nao_reagenda(cenario):
    db, reservas, reagendar, outbox = cenario

    with pytest.raises(ReagendamentoClienteNaoEncontrado):
        executar(db, reservas, email="b@example.com")

    assert ler_reserva(
        db, reservas["RESERVA-A"]
    ).data == date(2027, 12, 10)
    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_tenant_incorreto_rejeitado(cenario):
    db, reservas, reagendar, outbox = cenario

    with pytest.raises(ReagendamentoClienteNaoEncontrado):
        executar(db, reservas, tenant="barbearia-b")

    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_reserva_sem_vinculo_rejeitada(cenario):
    db, reservas, reagendar, outbox = cenario

    with pytest.raises(ReagendamentoClienteNaoEncontrado):
        executar(db, reservas, codigo="SEM-VINCULO")

    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_jwt_invalido_rejeitado(cenario):
    db, reservas, reagendar, outbox = cenario

    with pytest.raises(SessaoVinculoInvalida):
        executar(db, reservas, token="jwt-invalido")

    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_reserva_concluida_rejeitada(cenario):
    db, reservas, reagendar, outbox = cenario

    with pytest.raises(ReagendamentoClienteNaoPermitido):
        executar(db, reservas, codigo="CONCLUIDO")

    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_reserva_passada_rejeitada(cenario):
    db, reservas, reagendar, outbox = cenario

    with pytest.raises(ReagendamentoClienteNaoPermitido):
        executar(db, reservas, codigo="PASSADO")

    reagendar.assert_not_called()
    outbox.assert_not_called()


def test_conflito_disponibilidade_faz_rollback(cenario):
    db, reservas, reagendar, outbox = cenario

    reagendar.side_effect = HTTPException(
        status_code=409,
        detail="Horario indisponivel.",
    )

    with pytest.raises(HTTPException) as erro:
        executar(db, reservas)

    assert erro.value.status_code == 409
    assert ler_reserva(
        db, reservas["RESERVA-A"]
    ).data == date(2027, 12, 10)
    outbox.assert_not_called()


def test_falha_outbox_desfaz_reagendamento(cenario):
    db, reservas, reagendar, outbox = cenario

    outbox.side_effect = RuntimeError("Falha simulada")

    with pytest.raises(RuntimeError, match="Falha simulada"):
        executar(db, reservas)

    reserva = ler_reserva(db, reservas["RESERVA-A"])

    assert reserva.data == date(2027, 12, 10)
    assert reserva.horario == "14:00"


def test_parametros_invalidos_rejeitados(cenario):
    db, reservas, reagendar, outbox = cenario

    with pytest.raises(ValueError):
        executar(db, reservas, nova_data="")

    with pytest.raises(ValueError):
        executar(db, reservas, novo_horario="")

    reagendar.assert_not_called()
    outbox.assert_not_called()
