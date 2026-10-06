from datetime import datetime

import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from services import (
    lembrete_whatsapp_service
)


@pytest.fixture()
def ambiente_lembrete():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread":
                False,
        },
        poolclass=StaticPool,
    )

    tabelas = [
        models.Agendamento.__table__,
        models.ConfiguracaoAgenda.__table__,
        models.IntegracaoWhatsAppTenant.__table__,
        models.OutboxMensagemWhatsApp.__table__,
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

    db = Session()

    try:
        configuracao = (
            models.ConfiguracaoAgenda(
                barbearia_slug=
                    "empresa-teste",

                captar_whatsapp_lembretes=
                    True,
            )
        )

        integracao = (
            models.IntegracaoWhatsAppTenant(
                barbearia_slug=
                    "empresa-teste",

                phone_number_id=
                    "phone-123",

                ativo=
                    True,
            )
        )

        db.add_all(
            [
                configuracao,
                integracao,
            ]
        )

        db.commit()

    finally:
        db.close()

    return Session


def criar_agendamento(
    Session,
    *,
    horario="10:00",
    aceita=True,
    status="confirmado",
    telefone="81999999999",
    confirmado_cliente_em=None,
):
    db = Session()

    try:
        agendamento = models.Agendamento(
            barbearia_slug=
                "empresa-teste",

            cliente_nome=
                "Cliente Teste",

            servico=
                "Corte",

            profissional=
                "Profissional Teste",

            data=
                datetime(
                    2026,
                    9,
                    29,
                ).date(),

            horario=
                horario,

            valor=
                50.0,

            telefone_cliente=
                telefone,

            status=
                status,

            aceita_lembrete_whatsapp=
                aceita,

            confirmado_cliente_em=
                confirmado_cliente_em,
        )

        db.add(
            agendamento
        )

        db.commit()
        db.refresh(
            agendamento
        )

        return agendamento.id

    finally:
        db.close()


def executar(
    Session,
):
    db = Session()

    try:
        return (
            lembrete_whatsapp_service
            .enfileirar_lembretes_24h(
                db,
                agora=datetime(
                    2026,
                    9,
                    28,
                    10,
                    0,
                ),
            )
        )

    finally:
        db.close()


def test_enfileira_lembrete_24h(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    criar_agendamento(
        Session
    )

    resultado = executar(
        Session
    )

    assert (
        resultado["enfileirados"]
        == 1
    )

    db = Session()

    try:
        registro = (
            db.query(
                models.OutboxMensagemWhatsApp
            )
            .one()
        )

        assert (
            registro.barbearia_slug
            == "empresa-teste"
        )

        assert (
            registro.phone_number_id
            == "phone-123"
        )

        assert (
            registro.status
            == "pendente"
        )

        assert (
            "lembrete24h:"
            in registro.chave_idempotencia
        )

        assert (
            "29/09/2026"
            in registro.texto
        )

        assert (
            "10:00"
            in registro.texto
        )

    finally:
        db.close()


def test_execucao_repetida_e_idempotente(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    criar_agendamento(
        Session
    )

    primeira = executar(
        Session
    )

    segunda = executar(
        Session
    )

    assert primeira["enfileirados"] == 1
    assert segunda["enfileirados"] == 0

    db = Session()

    try:
        assert (
            db.query(
                models.OutboxMensagemWhatsApp
            )
            .count()
            == 1
        )

    finally:
        db.close()


def test_nao_enfileira_sem_consentimento(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    criar_agendamento(
        Session,
        aceita=False,
    )

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 0


def test_nao_enfileira_agendamento_cancelado(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    criar_agendamento(
        Session,
        status="cancelado",
    )

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 0


def test_nao_enfileira_fora_da_janela(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    criar_agendamento(
        Session,
        horario="12:00",
    )

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 0


def test_nao_enfileira_sem_integracao_ativa(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    criar_agendamento(
        Session
    )

    db = Session()

    try:
        integracao = (
            db.query(
                models.IntegracaoWhatsAppTenant
            )
            .one()
        )

        integracao.ativo = False

        db.commit()

    finally:
        db.close()

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 0


def test_nao_enfileira_quando_tenant_desabilita_lembretes(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    criar_agendamento(
        Session
    )

    db = Session()

    try:
        config = (
            db.query(
                models.ConfiguracaoAgenda
            )
            .one()
        )

        config.captar_whatsapp_lembretes = False

        db.commit()

    finally:
        db.close()

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 0


def test_chave_muda_quando_horario_muda(
    ambiente_lembrete,
):
    Session = ambiente_lembrete

    agendamento_id = criar_agendamento(
        Session
    )

    primeira = executar(
        Session
    )

    assert primeira["enfileirados"] == 1

    db = Session()

    try:
        agendamento = (
            db.query(
                models.Agendamento
            )
            .filter(
                models.Agendamento.id
                == agendamento_id
            )
            .one()
        )

        agendamento.horario = "10:10"

        db.commit()

    finally:
        db.close()

    segunda = executar(
        Session
    )

    assert segunda["enfileirados"] == 1

    db = Session()

    try:
        assert (
            db.query(
                models.OutboxMensagemWhatsApp
            )
            .count()
            == 2
        )

    finally:
        db.close()


def test_lembrete_inclui_link_publico_de_gestao(
    ambiente_lembrete,
    monkeypatch,
):
    Session = ambiente_lembrete

    monkeypatch.setattr(
        lembrete_whatsapp_service.settings,
        "frontend_base_url",
        "https://app.example.com/frontend/",
    )

    criar_agendamento(
        Session
    )

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 1

    db = Session()

    try:
        registro = (
            db.query(
                models.OutboxMensagemWhatsApp
            )
            .one()
        )

        assert (
            "Confirme sua presenca"
            in registro.texto
        )

        assert (
            "https://app.example.com/frontend/"
            "meus-agendamentos.html"
            "?tenant=empresa-teste"
            in registro.texto
        )

    finally:
        db.close()


def test_url_meus_agendamentos_remove_barra_final(
    monkeypatch,
):
    monkeypatch.setattr(
        lembrete_whatsapp_service.settings,
        "frontend_base_url",
        "https://app.example.com/frontend///",
    )

    url = (
        lembrete_whatsapp_service
        .montar_url_meus_agendamentos(
            "empresa-teste"
        )
    )

    assert url == (
        "https://app.example.com/frontend/"
        "meus-agendamentos.html"
        "?tenant=empresa-teste"
    )

def test_lembrete_pede_confirmacao_quando_pendente(
    ambiente_lembrete,
    monkeypatch,
):
    Session = ambiente_lembrete

    monkeypatch.setattr(
        lembrete_whatsapp_service.settings,
        "frontend_base_url",
        "https://app.example.com/frontend/",
    )

    criar_agendamento(
        Session
    )

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 1

    db = Session()

    try:
        registro = (
            db.query(
                models.OutboxMensagemWhatsApp
            )
            .one()
        )

        assert (
            "Confirme sua presenca"
            in registro.texto
        )

        assert (
            "meus-agendamentos.html"
            in registro.texto
        )

        assert (
            "Sua presenca ja esta confirmada."
            not in registro.texto
        )

    finally:
        db.close()


def test_lembrete_reconhece_presenca_confirmada(
    ambiente_lembrete,
    monkeypatch,
):
    Session = ambiente_lembrete

    monkeypatch.setattr(
        lembrete_whatsapp_service.settings,
        "frontend_base_url",
        "https://app.example.com/frontend/",
    )

    criar_agendamento(
        Session,
        confirmado_cliente_em=datetime(
            2026,
            9,
            28,
            8,
            30,
        ),
    )

    resultado = executar(
        Session
    )

    assert resultado["enfileirados"] == 1

    db = Session()

    try:
        registro = (
            db.query(
                models.OutboxMensagemWhatsApp
            )
            .one()
        )

        assert (
            "Sua presenca ja esta confirmada."
            in registro.texto
        )

        assert (
            "Para ver, reagendar ou cancelar:"
            in registro.texto
        )

        assert (
            "Confirme sua presenca"
            not in registro.texto
        )

    finally:
        db.close()
