from datetime import datetime

import models
from services import agendamento_service


def test_agendamento_possui_confirmacao_solicitada_em():
    momento = datetime(
        2026,
        10,
        8,
        21,
        30,
    )

    agendamento = models.Agendamento(
        confirmacao_solicitada_em=momento,
    )

    assert (
        agendamento.confirmacao_solicitada_em
        == momento
    )


def test_invalidacao_material_limpa_solicitacao_confirmacao():
    momento_confirmacao = datetime(
        2026,
        10,
        8,
        20,
        30,
    )

    momento_solicitacao = datetime(
        2026,
        10,
        8,
        20,
        0,
    )

    agendamento = models.Agendamento(
        confirmado_cliente_em=momento_confirmacao,
        confirmacao_cliente_origem="publico",
        confirmacao_solicitada_em=momento_solicitacao,
    )

    agendamento_service.invalidar_confirmacao_cliente_agendamento(
        agendamento
    )

    assert agendamento.confirmado_cliente_em is None
    assert agendamento.confirmacao_cliente_origem is None
    assert agendamento.confirmacao_solicitada_em is None


def test_invalidacao_sem_solicitacao_e_idempotente():
    agendamento = models.Agendamento(
        confirmado_cliente_em=None,
        confirmacao_cliente_origem=None,
        confirmacao_solicitada_em=None,
    )

    agendamento_service.invalidar_confirmacao_cliente_agendamento(
        agendamento
    )

    assert agendamento.confirmado_cliente_em is None
    assert agendamento.confirmacao_cliente_origem is None
    assert agendamento.confirmacao_solicitada_em is None
