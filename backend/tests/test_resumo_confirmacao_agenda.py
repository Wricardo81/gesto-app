from datetime import datetime

import models
from routers import agenda_router


def criar_agendamento(
    *,
    status="confirmado",
    confirmado_cliente_em=None,
    valor=100,
):
    return models.Agendamento(
        status=status,
        confirmado_cliente_em=confirmado_cliente_em,
        valor=valor,
    )


def test_resumo_separa_confirmacao_ativa_de_aguardando():
    agendamentos = [
        criar_agendamento(
            confirmado_cliente_em=datetime(
                2026,
                10,
                8,
                10,
                0,
            )
        ),
        criar_agendamento(),
        criar_agendamento(),
    ]

    resumo = agenda_router.calcular_resumo_agenda(
        agendamentos
    )

    assert resumo["confirmados"] == 3
    assert resumo["confirmados_cliente"] == 1
    assert resumo["aguardando_confirmacao_cliente"] == 2


def test_resumo_nao_conta_status_finalizados_como_aguardando():
    agendamentos = [
        criar_agendamento(
            status="concluido",
            confirmado_cliente_em=None,
        ),
        criar_agendamento(
            status="cancelado",
            confirmado_cliente_em=None,
        ),
        criar_agendamento(
            status="faltou",
            confirmado_cliente_em=None,
        ),
    ]

    resumo = agenda_router.calcular_resumo_agenda(
        agendamentos
    )

    assert resumo["confirmados"] == 0
    assert resumo["confirmados_cliente"] == 0
    assert resumo["aguardando_confirmacao_cliente"] == 0


def test_resumo_preserva_metricas_operacionais_existentes():
    agendamentos = [
        criar_agendamento(
            confirmado_cliente_em=datetime(
                2026,
                10,
                8,
                11,
                0,
            ),
            valor=120,
        ),
        criar_agendamento(
            status="concluido",
            valor=80,
        ),
        criar_agendamento(
            status="cancelado",
            valor=50,
        ),
        criar_agendamento(
            status="faltou",
            valor=40,
        ),
    ]

    resumo = agenda_router.calcular_resumo_agenda(
        agendamentos
    )

    assert resumo["total_agendamentos"] == 4
    assert resumo["confirmados"] == 1
    assert resumo["concluidos"] == 1
    assert resumo["cancelados"] == 1
    assert resumo["faltas"] == 1
    assert resumo["confirmados_cliente"] == 1
    assert resumo["aguardando_confirmacao_cliente"] == 0
    assert resumo["faturamento_previsto"] == 120
    assert resumo["faturamento_concluido"] == 80
