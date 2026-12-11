from datetime import date, timedelta, datetime

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from main import app

from routers import agendamento_router

from services import agendamento_service


@pytest.fixture()
def ambiente_booking_publico(
    monkeypatch,
):
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    tabelas = [
        models.Barbearia.__table__,
        models.ConfiguracaoAgenda.__table__,
        models.ServicoBarbearia.__table__,
        models.Profissional.__table__,
        models.ServicoProfissional.__table__,
        models.Agendamento.__table__,
        models.BloqueioAgenda.__table__,
        models.OutboxPush.__table__,
    ]

    for tabela in tabelas:
        tabela.create(
            bind=engine,
            checkfirst=True,
        )

    models.AvaliacaoAtendimento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    def override_get_db():
        db = Session()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[
        agendamento_router.get_db
    ] = override_get_db

    # O objetivo desta suite e congelar o contrato
    # de disponibilidade/agendamento, nao testar
    # novamente billing/acesso do tenant.
    monkeypatch.setattr(
        agendamento_router,
        "validar_empresa_pode_operar",
        lambda **kwargs: None,
    )

    monkeypatch.setattr(
        agendamento_service,
        "validar_acesso_operacional_tenant",
        lambda *args, **kwargs: None,
    )

    monkeypatch.setattr(
        agendamento_service.push_notification_service,
        "notificar_novo_agendamento_admin",
        lambda **kwargs: {
            "enviadas": 0,
            "falhas": 0,
            "desativadas": 0,
        },
    )

    monkeypatch.setattr(
        agendamento_router.push_notification_service,
        "notificar_cancelamento_agendamento_admin",
        lambda **kwargs: {
            "enviadas": 0,
            "falhas": 0,
            "desativadas": 0,
        },
    )

    monkeypatch.setattr(
        agendamento_router.push_notification_service,
        "notificar_reagendamento_agendamento_admin",
        lambda **kwargs: {
            "enviadas": 0,
            "falhas": 0,
            "desativadas": 0,
        },
    )

    client = TestClient(app)

    data_alvo = (
        date.today()
        + timedelta(days=10)
    )

    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Tenant Booking",
            slug="tenant-booking",
            plano_ativo=True,
            status_assinatura="active",
            status_pagamento="em_dia",
        )

        config = models.ConfiguracaoAgenda(
            barbearia_slug="tenant-booking",
            hora_abertura=9,
            hora_fechamento=12,
        )

        servico = models.ServicoBarbearia(
            barbearia_slug="tenant-booking",
            nome="Corte",
            preco=50,
            duracao=30,
        )

        profissional = models.Profissional(
            barbearia_slug="tenant-booking",
            nome="Ana",
        )

        db.add_all([
            empresa,
            config,
            servico,
            profissional,
        ])

        db.flush()

        vinculo = models.ServicoProfissional(
            barbearia_slug="tenant-booking",
            servico_id=servico.id,
            profissional_id=profissional.id,
        )

        db.add(vinculo)

        db.commit()

    finally:
        db.close()

    try:
        yield {
            "client": client,
            "Session": Session,
            "data": data_alvo,
        }

    finally:
        app.dependency_overrides.pop(
            agendamento_router.get_db,
            None,
        )


def url_horarios(data_alvo):
    return (
        "/api/tenant-booking/horarios/"
        f"{data_alvo.isoformat()}/30/Ana"
    )


def url_horarios_por_ids(
    data_alvo,
    servico_id=1,
    profissional_id=1,
):
    return (
        "/api/tenant-booking/horarios/"
        f"{data_alvo.isoformat()}/"
        f"servicos/{servico_id}/"
        f"profissionais/{profissional_id}"
    )


def payload_agendamento(
    data_alvo,
    horario,
):
    return {
        "cliente_nome":
            "Cliente Booking",

        "servico_id":
            1,

        "profissional_id":
            1,

        "data":
            data_alvo.isoformat(),

        "horario":
            horario,

        "telefone_cliente":
            "81999999999",

        "aceita_lembrete_whatsapp":
            True,

        "aceita_promocoes_whatsapp":
            False,
    }


def test_horarios_por_ids_usam_dados_reais_do_banco(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    db = Session()

    try:
        servico = (
            db.query(models.ServicoBarbearia)
            .filter(
                models.ServicoBarbearia.barbearia_slug
                == "tenant-booking",
                models.ServicoBarbearia.nome
                == "Corte",
            )
            .first()
        )

        profissional = (
            db.query(models.Profissional)
            .filter(
                models.Profissional.barbearia_slug
                == "tenant-booking",
                models.Profissional.nome
                == "Ana",
            )
            .first()
        )

        servico.duracao = 60
        db.commit()

        servico_id = servico.id
        profissional_id = profissional.id
    finally:
        db.close()

    resposta = client.get(
        url_horarios_por_ids(
            data_alvo,
            servico_id,
            profissional_id,
        )
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["servico_id"] == servico_id
    assert dados["profissional_id"] == profissional_id

    horarios = dados["horarios_disponiveis"]

    assert "09:00" in horarios


def test_horarios_por_ids_recusam_servico_inexistente(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    data_alvo = ambiente_booking_publico["data"]

    resposta = client.get(
        url_horarios_por_ids(
            data_alvo,
            servico_id=999999,
            profissional_id=1,
        )
    )

    assert resposta.status_code == 404


def test_horarios_por_ids_recusam_profissional_inexistente(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    db = Session()

    try:
        servico = (
            db.query(models.ServicoBarbearia)
            .filter(
                models.ServicoBarbearia.barbearia_slug
                == "tenant-booking"
            )
            .first()
        )

        servico_id = servico.id
    finally:
        db.close()

    resposta = client.get(
        url_horarios_por_ids(
            data_alvo,
            servico_id=servico_id,
            profissional_id=999999,
        )
    )

    assert resposta.status_code == 404


def test_horarios_por_ids_recusam_profissional_nao_apto(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    db = Session()

    try:
        servico = (
            db.query(models.ServicoBarbearia)
            .filter(
                models.ServicoBarbearia.barbearia_slug
                == "tenant-booking"
            )
            .first()
        )

        outro = models.Profissional(
            barbearia_slug="tenant-booking",
            nome="Bruno",
        )

        db.add(outro)
        db.commit()
        db.refresh(outro)

        servico_id = servico.id
        profissional_id = outro.id
    finally:
        db.close()

    resposta = client.get(
        url_horarios_por_ids(
            data_alvo,
            servico_id,
            profissional_id,
        )
    )

    assert resposta.status_code == 409


def test_disponibilidade_prefere_servico_id_do_agendamento(
    ambiente_booking_publico,
):
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    db = Session()

    try:
        servico_longo = models.ServicoBarbearia(
            barbearia_slug="tenant-booking",
            nome="Servico Longo",
            preco=100,
            duracao=60,
        )

        db.add(servico_longo)
        db.flush()

        db.add(
            models.Agendamento(
                barbearia_slug="tenant-booking",
                cliente_nome="Cliente Estrutural",
                telefone_cliente="81977777777",
                servico="Corte",
                servico_id=servico_longo.id,
                profissional="Ana",
                data=data_alvo,
                horario="09:00",
                valor=100,
                status="confirmado",
            )
        )

        db.commit()

        resultado = (
            agendamento_service
            .obter_horarios_disponiveis(
                db=db,
                tenant_slug="tenant-booking",
                data_agendamento=data_alvo.isoformat(),
                duracao_minutos=30,
                profissional_nome="Ana",
            )
        )
    finally:
        db.close()

    assert "09:00" not in resultado["horarios_disponiveis"]
    assert "09:30" not in resultado["horarios_disponiveis"]
    assert "10:00" in resultado["horarios_disponiveis"]


def test_horario_livre_aparece_na_disponibilidade(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    resposta = client.get(
        url_horarios(data_alvo)
    )

    assert resposta.status_code == 200

    horarios = resposta.json()[
        "horarios_disponiveis"
    ]

    assert "09:00" in horarios
    assert "10:00" in horarios
    assert "11:30" in horarios


def test_horario_ocupado_desaparece_da_disponibilidade(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    db = Session()

    try:
        db.add(
            models.Agendamento(
                barbearia_slug=
                    "tenant-booking",

                cliente_nome=
                    "Cliente Existente",

                servico=
                    "Corte",

                profissional=
                    "Ana",

                data=
                    data_alvo,

                horario=
                    "09:30",

                valor=
                    50,

                telefone_cliente=
                    "81988888888",

                status=
                    "confirmado",
            )
        )

        db.commit()

    finally:
        db.close()

    resposta = client.get(
        url_horarios(data_alvo)
    )

    assert resposta.status_code == 200

    horarios = resposta.json()[
        "horarios_disponiveis"
    ]

    assert "09:30" not in horarios

    assert "09:00" in horarios
    assert "10:00" in horarios


def test_bloqueio_remove_horario_da_disponibilidade(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    db = Session()

    try:
        db.add(
            models.BloqueioAgenda(
                barbearia_slug=
                    "tenant-booking",

                profissional=
                    "Ana",

                data=
                    data_alvo,

                horario_inicio=
                    "10:30",

                horario_fim=
                    "11:00",

                dia_inteiro=
                    False,

                motivo=
                    "Intervalo",
            )
        )

        db.commit()

    finally:
        db.close()

    resposta = client.get(
        url_horarios(data_alvo)
    )

    assert resposta.status_code == 200

    horarios = resposta.json()[
        "horarios_disponiveis"
    ]

    assert "10:30" not in horarios

    assert "10:00" in horarios
    assert "11:00" in horarios


def test_agendamento_valido_persiste_com_codigo_publico(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    resposta = client.post(
        "/api/tenant-booking/agendar",
        json=payload_agendamento(
            data_alvo,
            "11:00",
        ),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["status"] == "confirmado"

    assert dados["servico"] == "Corte"
    assert dados["profissional"] == "Ana"
    assert dados["horario"] == "11:00"

    # O backend deve usar o preco real
    # cadastrado, ignorando o valor enviado
    # pelo cliente.
    assert dados["valor"] == 50

    assert dados["codigo_publico"]

    db = Session()

    try:
        agendamento = (
            db.query(
                models.Agendamento
            )
            .filter(
                models.Agendamento.barbearia_slug
                == "tenant-booking",

                models.Agendamento.profissional
                == "Ana",

                models.Agendamento.data
                == data_alvo,

                models.Agendamento.horario
                == "11:00",
            )
            .first()
        )

        assert agendamento is not None

        assert (
            agendamento.codigo_publico
            == dados["codigo_publico"]
        )

        assert agendamento.valor == 50

    finally:
        db.close()


def test_criacao_adquire_lock_antes_da_disponibilidade(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    eventos = []

    lock_original = (
        agendamento_service
        .agendamento_repository
        .bloquear_agenda_profissional_dia
    )

    disponibilidade_original = (
        agendamento_service
        .obter_horarios_disponiveis
    )

    def lock_spy(
        db,
        *,
        tenant_slug,
        profissional_nome,
        data_agendamento,
        profissional_id=None,
    ):
        eventos.append(
            "lock"
        )

        return lock_original(
            db=db,
            tenant_slug=tenant_slug,
            profissional_nome=
                profissional_nome,
            data_agendamento=
                data_agendamento,
            profissional_id=profissional_id,
        )

    def disponibilidade_spy(
        *args,
        **kwargs,
    ):
        eventos.append(
            "disponibilidade"
        )

        return disponibilidade_original(
            *args,
            **kwargs,
        )

    monkeypatch.setattr(
        agendamento_service
        .agendamento_repository,
        "bloquear_agenda_profissional_dia",
        lock_spy,
    )

    monkeypatch.setattr(
        agendamento_service,
        "obter_horarios_disponiveis",
        disponibilidade_spy,
    )

    resposta = client.post(
        "/api/tenant-booking/agendar",
        json=payload_agendamento(
            data_alvo,
            "11:00",
        ),
    )

    assert (
        resposta.status_code
        == 200
    )

    assert eventos[:2] == [
        "lock",
        "disponibilidade",
    ]


def test_disponibilidade_recusa_inicio_que_sobrepoe_servico_longo(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    db = Session()

    try:
        servico_longo = (
            models.ServicoBarbearia(
                barbearia_slug=
                    "tenant-booking",

                nome=
                    "Procedimento Longo",

                preco=
                    120,

                duracao=
                    60,
            )
        )

        db.add(
            servico_longo
        )

        db.flush()

        profissional = (
            db.query(
                models.Profissional
            )
            .filter(
                models.Profissional
                .barbearia_slug
                == "tenant-booking",

                models.Profissional
                .nome
                == "Ana",
            )
            .first()
        )

        db.add(
            models.ServicoProfissional(
                barbearia_slug=
                    "tenant-booking",

                servico_id=
                    servico_longo.id,

                profissional_id=
                    profissional.id,
            )
        )

        db.add(
            models.Agendamento(
                barbearia_slug=
                    "tenant-booking",

                cliente_nome=
                    "Cliente Longo",

                servico=
                    "Procedimento Longo",

                profissional=
                    "Ana",

                data=
                    data_alvo,

                horario=
                    "09:00",

                valor=
                    120,

                telefone_cliente=
                    "81988888888",

                status=
                    "confirmado",
            )
        )

        db.commit()

    finally:
        db.close()

    resposta = client.get(
        url_horarios(
            data_alvo
        )
    )

    assert (
        resposta.status_code
        == 200
    )

    horarios = resposta.json()[
        "horarios_disponiveis"
    ]

    assert (
        "09:00"
        not in horarios
    )

    assert (
        "09:30"
        not in horarios
    )

    assert (
        "10:00"
        in horarios
    )


def test_agendamento_recusa_horario_que_ficou_ocupado(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    primeira = client.post(
        "/api/tenant-booking/agendar",
        json=payload_agendamento(
            data_alvo,
            "10:00",
        ),
    )

    assert primeira.status_code == 200

    segunda = client.post(
        "/api/tenant-booking/agendar",
        json={
            **payload_agendamento(
                data_alvo,
                "10:00",
            ),
            "cliente_nome":
                "Segundo Cliente",
            "telefone_cliente":
                "81977777777",
        },
    )

    assert segunda.status_code == 409

    detalhe = segunda.json().get(
        "detail"
    )

    assert detalhe



def criar_agendamento_para_reagendamento(
    Session,
    data_alvo,
    *,
    horario="09:00",
    telefone="81999999999",
    status="confirmado",
    confirmado_cliente_em=None,
):
    db = Session()

    try:
        agendamento = models.Agendamento(
            codigo_publico="codigo-reagendamento",
            barbearia_slug="tenant-booking",
            cliente_nome="Cliente Booking",
            servico="Corte",
            profissional="Ana",
            data=data_alvo,
            horario=horario,
            valor=50,
            telefone_cliente=telefone,
            status=status,
            confirmado_cliente_em=confirmado_cliente_em,
            confirmacao_cliente_origem=(
                "publico"
                if confirmado_cliente_em
                else None
            ),
        )

        db.add(
            agendamento
        )

        db.commit()
        db.refresh(
            agendamento
        )

        return {
            "id":
                agendamento.id,

            "codigo_publico":
                agendamento.codigo_publico,
        }

    finally:
        db.close()


def payload_reagendamento(
    data_alvo,
    horario,
    telefone="81999999999",
):
    return {
        "telefone_cliente":
            telefone,

        "data":
            data_alvo.isoformat(),

        "horario":
            horario,
    }


def url_reagendamento(
    codigo_publico,
):
    return (
        "/api/tenant-booking/"
        "agendamentos/publico/"
        f"{codigo_publico}/reagendar"
    )


def test_gets_publicos_expoem_permissao_reagendamento(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
        )
    )

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81999999999",
    )

    lista = client.get(
        "/api/tenant-booking/"
        "agendamentos/publico"
        "?telefone=81999999999",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert lista.status_code == 200

    agendamentos = lista.json()[
        "agendamentos"
    ]

    assert len(agendamentos) == 1

    assert (
        agendamentos[0][
            "pode_reagendar"
        ]
        is True
    )

    from types import SimpleNamespace
    from services.acesso_individual_cliente_service import (
        gerar_credencial_acesso_individual,
    )

    chave_individual = "chave-isolada-detalhe-booking-testes"

    monkeypatch.setattr(
        agendamento_router,
        "get_settings",
        lambda: SimpleNamespace(
            cliente_acesso_individual_secret_key=chave_individual
        ),
    )

    credencial_individual = gerar_credencial_acesso_individual(
        tenant_slug="tenant-booking",
        codigo_publico=original["codigo_publico"],
        chave_secreta=chave_individual,
    )

    detalhe = client.get(
        "/api/tenant-booking/"
        "agendamentos/publico/"
        + original["codigo_publico"],
        headers={
            "Authorization": f"Bearer {credencial_individual}"
        },
    )

    assert detalhe.status_code == 200

    assert (
        detalhe.json()[
            "agendamento"
        ][
            "pode_reagendar"
        ]
        is True
    )


def test_reagendamento_publico_valido_preserva_identidade(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            horario="09:00",
        )
    )

    nova_data = (
        data_alvo
        + timedelta(days=1)
    )

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81999999999",
    )

    resposta = client.put(
        url_reagendamento(
            original["codigo_publico"]
        ),
        json=payload_reagendamento(
            nova_data,
            "10:00",
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200

    dados = resposta.json()[
        "agendamento"
    ]

    assert (
        dados["codigo_publico"]
        == original["codigo_publico"]
    )

    assert (
        dados["data"]
        == nova_data.isoformat()
    )

    assert dados["horario"] == "10:00"
    assert dados["servico"] == "Corte"
    assert dados["profissional"] == "Ana"
    assert dados["valor"] == 50

    assert (
        dados["pode_reagendar"]
        is True
    )

    db = Session()

    try:
        agendamento = (
            db.query(
                models.Agendamento
            )
            .filter(
                models.Agendamento.id
                == original["id"]
            )
            .first()
        )

        assert agendamento is not None

        assert (
            agendamento.id
            == original["id"]
        )

        assert (
            agendamento.codigo_publico
            == original["codigo_publico"]
        )

        assert agendamento.data == nova_data
        assert agendamento.horario == "10:00"

    finally:
        db.close()



def test_reagendamento_publico_limpa_confirmacao_cliente(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            horario="09:00",
            confirmado_cliente_em=datetime(
                2026,
                10,
                6,
                12,
                0,
            ),
        )
    )

    nova_data = (
        data_alvo
        + timedelta(days=1)
    )

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81999999999",
    )

    resposta = client.put(
        url_reagendamento(
            original["codigo_publico"]
        ),
        json=payload_reagendamento(
            nova_data,
            "10:00",
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200

    dados = resposta.json()[
        "agendamento"
    ]

    assert dados["confirmado_cliente_em"] is None
    assert dados["confirmacao_cliente_origem"] is None

    db = Session()

    try:
        agendamento = (
            db.query(
                models.Agendamento
            )
            .filter(
                models.Agendamento.id
                == original["id"]
            )
            .first()
        )

        assert agendamento is not None

        assert (
            agendamento.confirmado_cliente_em
            is None
        )

        assert (
            agendamento.confirmacao_cliente_origem
            is None
        )

    finally:
        db.close()

def test_reagendamento_publico_recusa_telefone_incorreto(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
        )
    )

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81900000000",
    )

    resposta = client.put(
        url_reagendamento(
            original["codigo_publico"]
        ),
        json=payload_reagendamento(
            data_alvo
            + timedelta(days=1),

            "10:00",

            telefone=
                "81900000000",
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 403


def test_reagendamento_publico_recusa_horario_ocupado(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            horario="09:00",
        )
    )

    db = Session()

    try:
        db.add(
            models.Agendamento(
                codigo_publico=
                    "outro-codigo",

                barbearia_slug=
                    "tenant-booking",

                cliente_nome=
                    "Outro Cliente",

                servico=
                    "Corte",

                profissional=
                    "Ana",

                data=
                    data_alvo,

                horario=
                    "10:00",

                valor=
                    50,

                telefone_cliente=
                    "81977777777",

                status=
                    "confirmado",
            )
        )

        db.commit()

    finally:
        db.close()

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81999999999",
    )

    resposta = client.put(
        url_reagendamento(
            original["codigo_publico"]
        ),
        json=payload_reagendamento(
            data_alvo,
            "10:00",
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 409

    db = Session()

    try:
        agendamento = (
            db.query(
                models.Agendamento
            )
            .filter(
                models.Agendamento.id
                == original["id"]
            )
            .first()
        )

        assert (
            agendamento.horario
            == "09:00"
        )

    finally:
        db.close()


@pytest.mark.parametrize(
    "status",
    [
        "cancelado",
        "concluido",
        "faltou",
    ],
)
def test_reagendamento_publico_recusa_status_finalizado(
    ambiente_booking_publico,
    status,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            status=status,
        )
    )

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81999999999",
    )

    resposta = client.put(
        url_reagendamento(
            original["codigo_publico"]
        ),
        json=payload_reagendamento(
            data_alvo
            + timedelta(days=1),

            "10:00",
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 403


def test_disponibilidade_pode_ignorar_proprio_agendamento(
    ambiente_booking_publico,
):
    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            horario="09:00",
        )
    )

    db = Session()

    try:
        resultado_normal = (
            agendamento_service
            .obter_horarios_disponiveis(
                db=db,
                tenant_slug=
                    "tenant-booking",

                data_agendamento=
                    data_alvo.isoformat(),

                duracao_minutos=
                    30,

                profissional_nome=
                    "Ana",
            )
        )

        resultado_ignorando = (
            agendamento_service
            .obter_horarios_disponiveis(
                db=db,
                tenant_slug=
                    "tenant-booking",

                data_agendamento=
                    data_alvo.isoformat(),

                duracao_minutos=
                    30,

                profissional_nome=
                    "Ana",

                agendamento_id_ignorar=
                    original["id"],
            )
        )

        assert (
            "09:00"
            not in resultado_normal[
                "horarios_disponiveis"
            ]
        )

        assert (
            "09:00"
            in resultado_ignorando[
                "horarios_disponiveis"
            ]
        )

    finally:
        db.close()



def url_horarios_reagendamento(
    codigo_publico,
    data_alvo,
    telefone="81999999999",
):
    return (
        "/api/tenant-booking/"
        "agendamentos/publico/"
        f"{codigo_publico}/"
        "horarios-reagendamento"
        f"?telefone={telefone}"
        f"&data={data_alvo.isoformat()}"
    )


def test_horarios_reagendamento_ignoram_proprio_agendamento(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            horario="09:00",
        )
    )

    resposta = client.get(
        url_horarios_reagendamento(
            original["codigo_publico"],
            data_alvo,
        )
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["servico"] == "Corte"
    assert dados["profissional"] == "Ana"

    assert (
        "09:00"
        in dados[
            "horarios_disponiveis"
        ]
    )


def test_horarios_reagendamento_recusam_telefone_incorreto(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
        )
    )

    resposta = client.get(
        url_horarios_reagendamento(
            original["codigo_publico"],
            data_alvo,
            telefone="81900000000",
        )
    )

    assert resposta.status_code == 403


def test_horarios_reagendamento_recusam_status_finalizado(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            status="concluido",
        )
    )

    resposta = client.get(
        url_horarios_reagendamento(
            original["codigo_publico"],
            data_alvo,
        )
    )

    assert resposta.status_code == 403



def test_reagendamento_publico_recusa_mesma_data_e_horario(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico[
        "client"
    ]

    Session = ambiente_booking_publico[
        "Session"
    ]

    data_alvo = ambiente_booking_publico[
        "data"
    ]

    original = (
        criar_agendamento_para_reagendamento(
            Session,
            data_alvo,
            horario="09:00",
        )
    )

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81999999999",
    )

    resposta = client.put(
        url_reagendamento(
            original["codigo_publico"]
        ),
        json=payload_reagendamento(
            data_alvo,
            "09:00",
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 422

    db = Session()

    try:
        agendamento = (
            db.query(
                models.Agendamento
            )
            .filter(
                models.Agendamento.id
                == original["id"]
            )
            .first()
        )

        assert agendamento is not None

        assert (
            agendamento.data
            == data_alvo
        )

        assert (
            agendamento.horario
            == "09:00"
        )

    finally:
        db.close()



def test_booking_publico_respeita_servico_id_com_nome_duplicado(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    db = Session()

    try:
        servico_original = (
            db.query(models.ServicoBarbearia)
            .filter(
                models.ServicoBarbearia.barbearia_slug
                == "tenant-booking",
                models.ServicoBarbearia.nome
                == "Corte",
            )
            .first()
        )

        profissional = (
            db.query(models.Profissional)
            .filter(
                models.Profissional.barbearia_slug
                == "tenant-booking",
                models.Profissional.nome
                == "Ana",
            )
            .first()
        )

        servico_duplicado = models.ServicoBarbearia(
            barbearia_slug="tenant-booking",
            nome="Corte",
            preco=125,
            duracao=60,
        )

        db.add(servico_duplicado)
        db.flush()

        db.add(
            models.ServicoProfissional(
                barbearia_slug="tenant-booking",
                servico_id=servico_duplicado.id,
                profissional_id=profissional.id,
            )
        )

        db.commit()

        servico_duplicado_id = servico_duplicado.id
        profissional_id = profissional.id

        assert (
            servico_original.id
            != servico_duplicado_id
        )
    finally:
        db.close()

    payload = {
        "cliente_nome": "Cliente Estrutural",
        "servico_id": servico_duplicado_id,
        "profissional_id": profissional_id,
        "data": data_alvo.isoformat(),
        "horario": "11:00",
        "telefone_cliente": "81999999999",
        "aceita_lembrete_whatsapp": True,
        "aceita_promocoes_whatsapp": False,
    }

    resposta = client.post(
        "/api/tenant-booking/agendar",
        json=payload,
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["servico_id"] == servico_duplicado_id
    assert dados["servico"] == "Corte"
    assert dados["valor"] == 125

    db = Session()

    try:
        agendamento = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id
                == dados["id"]
            )
            .one()
        )

        assert (
            agendamento.servico_id
            == servico_duplicado_id
        )
        assert agendamento.valor == 125
    finally:
        db.close()


def test_booking_publico_ignora_dados_comerciais_extras(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    payload = payload_agendamento(
        data_alvo,
        "11:00",
    )

    payload.update({
        "servico": "Servico Manipulado",
        "profissional": "Profissional Manipulado",
        "valor": 999999,
    })

    resposta = client.post(
        "/api/tenant-booking/agendar",
        json=payload,
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["servico"] == "Corte"
    assert dados["profissional"] == "Ana"
    assert dados["valor"] == 50

    db = Session()

    try:
        agendamento = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id
                == dados["id"]
            )
            .one()
        )

        assert agendamento.servico == "Corte"
        assert agendamento.profissional == "Ana"
        assert agendamento.valor == 50
        assert agendamento.servico_id == 1
    finally:
        db.close()


def test_booking_publico_persiste_servico_id(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    resposta = client.post(
        "/api/tenant-booking/agendar",
        json=payload_agendamento(
            data_alvo,
            "11:00",
        ),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["servico_id"] is not None

    db = Session()

    try:
        agendamento = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id
                == dados["id"]
            )
            .one()
        )

        servico = (
            db.query(models.ServicoBarbearia)
            .filter(
                models.ServicoBarbearia.barbearia_slug
                == "tenant-booking",
                models.ServicoBarbearia.nome
                == "Corte",
            )
            .one()
        )

        assert agendamento.servico == "Corte"
        assert agendamento.servico_id == servico.id
        assert dados["servico_id"] == servico.id
    finally:
        db.close()


# BITSAGENDA REGRESSAO HORARIO CANCELADO 22F22
def test_reutilizar_horario_cancelado_deve_ser_permitido(
    ambiente_booking_publico,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    primeira = client.post(
        "/api/tenant-booking/agendar",
        json=payload_agendamento(
            data_alvo,
            "10:00",
        ),
    )

    assert primeira.status_code == 200

    db = Session()

    try:
        agendamento = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.barbearia_slug
                == "tenant-booking",
                models.Agendamento.profissional
                == "Ana",
                models.Agendamento.data
                == data_alvo,
                models.Agendamento.horario
                == "10:00",
            )
            .one()
        )

        agendamento.status = "cancelado"
        db.commit()

        disponibilidade = (
            agendamento_service.obter_horarios_disponiveis(
                db=db,
                tenant_slug="tenant-booking",
                data_agendamento=data_alvo.isoformat(),
                duracao_minutos=30,
                profissional_nome="Ana",
            )
        )

        assert (
            "10:00"
            in disponibilidade["horarios_disponiveis"]
        )

    finally:
        db.close()

    segunda = client.post(
        "/api/tenant-booking/agendar",
        json={
            **payload_agendamento(
                data_alvo,
                "10:00",
            ),
            "cliente_nome": "Segundo Cliente",
            "telefone_cliente": "81977777777",
        },
    )

    assert segunda.status_code == 200, (
        f"Horario cancelado nao reutilizado: "
        f"HTTP {segunda.status_code} - "
        f"{segunda.text[:300]}"
    )



def test_renomeacao_mantem_horario_ocupado_por_id(
    ambiente_booking_publico,
):
    Session = ambiente_booking_publico["Session"]
    client = ambiente_booking_publico["client"]
    data_alvo = ambiente_booking_publico["data"]

    with Session() as db:
        profissional = db.query(models.Profissional).filter_by(
            barbearia_slug="tenant-booking",
            nome="Ana",
        ).one()

        servico = db.query(models.ServicoBarbearia).filter_by(
            barbearia_slug="tenant-booking",
            nome="Corte",
        ).one()

        profissional_id = profissional.id
        servico_id = servico.id

        db.add(models.Agendamento(
            barbearia_slug="tenant-booking",
            cliente_nome="Cliente Nome Antigo",
            servico="Corte",
            servico_id=servico_id,
            profissional="Ana",
            profissional_id=profissional_id,
            data=data_alvo,
            horario="09:30",
            valor=50,
            telefone_cliente="81988888888",
            status="confirmado",
        ))

        # Simula a futura renomeacao preservando o ID.
        profissional.nome = "Ana Silva"
        db.commit()

    resposta = client.get(
        url_horarios_por_ids(
            data_alvo,
            servico_id,
            profissional_id,
        )
    )

    assert resposta.status_code == 200
    assert resposta.json()["profissional_id"] == profissional_id
    assert "09:30" not in resposta.json()["horarios_disponiveis"]


def test_reserva_historica_sem_id_mantem_horario_ocupado(
    ambiente_booking_publico,
):
    Session = ambiente_booking_publico["Session"]
    client = ambiente_booking_publico["client"]
    data_alvo = ambiente_booking_publico["data"]

    with Session() as db:
        profissional = db.query(models.Profissional).filter_by(
            barbearia_slug="tenant-booking",
            nome="Ana",
        ).one()

        servico = db.query(models.ServicoBarbearia).filter_by(
            barbearia_slug="tenant-booking",
            nome="Corte",
        ).one()

        profissional_id = profissional.id
        servico_id = servico.id

        db.add(models.Agendamento(
            barbearia_slug="tenant-booking",
            cliente_nome="Cliente Historico",
            servico="Corte",
            servico_id=servico_id,
            profissional="Ana",
            profissional_id=None,
            data=data_alvo,
            horario="09:30",
            valor=50,
            telefone_cliente="81988888888",
            status="confirmado",
        ))

        db.commit()

    resposta = client.get(
        url_horarios_por_ids(
            data_alvo,
            servico_id,
            profissional_id,
        )
    )

    assert resposta.status_code == 200
    assert "09:30" not in resposta.json()["horarios_disponiveis"]


def test_id_diferente_nao_bloqueia_horario_pelo_nome(
    ambiente_booking_publico,
):
    Session = ambiente_booking_publico["Session"]
    client = ambiente_booking_publico["client"]
    data_alvo = ambiente_booking_publico["data"]

    with Session() as db:
        ana = db.query(models.Profissional).filter_by(
            barbearia_slug="tenant-booking",
            nome="Ana",
        ).one()

        servico = db.query(models.ServicoBarbearia).filter_by(
            barbearia_slug="tenant-booking",
            nome="Corte",
        ).one()

        outro = models.Profissional(
            barbearia_slug="tenant-booking",
            nome="Beatriz",
        )

        db.add(outro)
        db.flush()

        ana_id = ana.id
        servico_id = servico.id

        db.add(models.Agendamento(
            barbearia_slug="tenant-booking",
            cliente_nome="Cliente Outro Profissional",
            servico="Corte",
            servico_id=servico_id,
            # Texto historico divergente da identidade por ID.
            profissional="Ana",
            profissional_id=outro.id,
            data=data_alvo,
            horario="09:30",
            valor=50,
            telefone_cliente="81988888888",
            status="confirmado",
        ))

        db.commit()

    resposta = client.get(
        url_horarios_por_ids(
            data_alvo,
            servico_id,
            ana_id,
        )
    )

    assert resposta.status_code == 200
    assert "09:30" in resposta.json()["horarios_disponiveis"]


def test_reagendamento_apos_renomeacao_preserva_identidade(
    ambiente_booking_publico,
    monkeypatch,
):
    client = ambiente_booking_publico["client"]
    Session = ambiente_booking_publico["Session"]
    data_alvo = ambiente_booking_publico["data"]

    original = criar_agendamento_para_reagendamento(
        Session,
        data_alvo,
        horario="09:00",
    )

    with Session() as db:
        profissional = db.query(models.Profissional).filter_by(
            barbearia_slug="tenant-booking",
            nome="Ana",
        ).one()

        reserva = db.query(models.Agendamento).filter_by(
            id=original["id"],
            barbearia_slug="tenant-booking",
        ).one()

        profissional_id = profissional.id

        # Vincula a reserva antiga ao ID antes da renomeacao.
        reserva.profissional_id = profissional_id
        profissional.nome = "Ana Silva"

        db.commit()

    nova_data = data_alvo + timedelta(days=1)

    token = _criar_token_cliente_booking_teste(
        Session=Session,
        monkeypatch=monkeypatch,
        tenant="tenant-booking",
        telefone="81999999999",
    )

    resposta = client.put(
        url_reagendamento(original["codigo_publico"]),
        json=payload_reagendamento(
            nova_data,
            "10:00",
        ),
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200, resposta.text

    dados = resposta.json()["agendamento"]

    assert dados["codigo_publico"] == original["codigo_publico"]
    assert dados["data"] == nova_data.isoformat()
    assert dados["horario"] == "10:00"

    with Session() as db:
        reserva = db.query(models.Agendamento).filter_by(
            id=original["id"],
            barbearia_slug="tenant-booking",
        ).one()

        profissional = db.get(
            models.Profissional,
            profissional_id,
        )

        assert profissional is not None
        assert profissional.nome == "Ana Silva"
        assert profissional.barbearia_slug == "tenant-booking"

        assert reserva.id == original["id"]
        assert reserva.codigo_publico == original["codigo_publico"]
        assert reserva.barbearia_slug == "tenant-booking"

        assert reserva.profissional_id == profissional_id
        assert reserva.profissional == "Ana"
        assert reserva.data == nova_data
        assert reserva.horario == "10:00"



def _criar_token_cliente_booking_teste(
    *,
    Session,
    monkeypatch,
    tenant,
    telefone,
):
    """Prepara uma sessao OTP apenas no SQLite dos testes."""
    from datetime import UTC, datetime, timedelta

    from settings import get_settings
    from services.cliente_verificacao_service import (
        calcular_hash_sessao_cliente,
        gerar_token_sessao_cliente,
    )

    chave = "segredo-isolado-booking-otp-testes"

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        chave,
    )

    models.SessaoVerificadaCliente.__table__.create(
        bind=Session.kw["bind"],
        checkfirst=True,
    )

    telefone_normalizado = (
        agendamento_router.normalizar_telefone_cliente(
            telefone
        )
    )

    assert telefone_normalizado

    token = gerar_token_sessao_cliente()
    agora = datetime.now(UTC).replace(tzinfo=None)

    with Session() as db:
        db.add(
            models.SessaoVerificadaCliente(
                barbearia_slug=tenant,
                telefone_cliente=telefone_normalizado,
                token_hash=calcular_hash_sessao_cliente(
                    token=token,
                    tenant_slug=tenant,
                    chave_secreta=chave,
                ),
                criado_em=agora,
                expira_em=agora + timedelta(minutes=30),
            )
        )
        db.commit()

    return token
