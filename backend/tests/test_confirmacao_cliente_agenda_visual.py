from datetime import date, datetime

import models

from routers import agenda_router


def criar_agendamento(confirmado_cliente_em=None):
    return models.Agendamento(
        id=123,
        barbearia_slug="tenant-teste",
        codigo_publico="codigo-publico",
        cliente_nome="Cliente Teste",
        telefone_cliente="81999999999",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 10, 15),
        horario="09:10",
        valor=100,
        status="confirmado",
        confirmado_cliente_em=confirmado_cliente_em,
        confirmacao_cliente_origem=(
            "publico"
            if confirmado_cliente_em
            else None
        ),
    )


def test_serializador_agenda_visual_expoe_confirmacao_pendente(
    monkeypatch,
):
    monkeypatch.setattr(
        agenda_router,
        "obter_duracao_servico",
        lambda db, tenant_slug, servico_nome: 30,
    )

    resultado = (
        agenda_router
        .serializar_agendamento_agenda(
            db=None,
            agendamento=criar_agendamento(),
        )
    )

    assert resultado["status"] == "confirmado"
    assert resultado["confirmado_cliente_em"] is None
    assert resultado["confirmacao_cliente_origem"] is None
    assert resultado["confirmacao_solicitada_em"] is None


def test_serializador_agenda_visual_expoe_confirmacao_ativa(
    monkeypatch,
):
    confirmado_em = datetime(
        2026,
        10,
        6,
        18,
        0,
    )

    monkeypatch.setattr(
        agenda_router,
        "obter_duracao_servico",
        lambda db, tenant_slug, servico_nome: 30,
    )

    resultado = (
        agenda_router
        .serializar_agendamento_agenda(
            db=None,
            agendamento=criar_agendamento(
                confirmado_cliente_em=confirmado_em,
            ),
        )
    )

    assert (
        resultado["confirmado_cliente_em"]
        == confirmado_em.isoformat()
    )

    assert (
        resultado["confirmacao_cliente_origem"]
        == "publico"
    )


def test_serializador_agenda_visual_expoe_solicitacao_confirmacao(
    monkeypatch,
):
    solicitado_em = datetime(
        2026,
        10,
        7,
        21,
        0,
    )

    monkeypatch.setattr(
        agenda_router,
        "obter_duracao_servico",
        lambda db, tenant_slug, servico_nome: 30,
    )

    agendamento = criar_agendamento(
        confirmado_cliente_em=None,
    )

    agendamento.confirmacao_solicitada_em = (
        solicitado_em
    )

    resultado = (
        agenda_router
        .serializar_agendamento_agenda(
            db=None,
            agendamento=agendamento,
        )
    )

    assert (
        resultado["confirmacao_solicitada_em"]
        == solicitado_em.isoformat()
    )
