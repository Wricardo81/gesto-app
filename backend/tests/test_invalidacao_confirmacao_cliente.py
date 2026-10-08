from datetime import datetime

import models
from services import agendamento_service


def test_invalidar_confirmacao_cliente_agendamento():
    agendamento = models.Agendamento(
        confirmado_cliente_em=datetime(
            2026,
            10,
            7,
            18,
            30,
        ),
        confirmacao_cliente_origem="publico",
    )

    agendamento_service.invalidar_confirmacao_cliente_agendamento(
        agendamento
    )

    assert agendamento.confirmado_cliente_em is None
    assert agendamento.confirmacao_cliente_origem is None


def test_invalidacao_e_idempotente_sem_confirmacao():
    agendamento = models.Agendamento(
        confirmado_cliente_em=None,
        confirmacao_cliente_origem=None,
    )

    agendamento_service.invalidar_confirmacao_cliente_agendamento(
        agendamento
    )

    assert agendamento.confirmado_cliente_em is None
    assert agendamento.confirmacao_cliente_origem is None
