import pytest

from datetime import date, datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from routers import agendamento_router


@pytest.fixture()
def ambiente_avaliacoes_admin():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    models.Agendamento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.AvaliacaoAtendimento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    app = FastAPI()

    app.include_router(
        agendamento_router.router
    )

    def override_get_db():
        db = Session()

        try:
            yield db
        finally:
            db.close()

    def override_tenant():
        return "tenant-a"

    def override_contexto():
        return {
            "papel": "gestor",
            "permissoes": ["*"],
        }

    app.dependency_overrides[
        agendamento_router.get_db
    ] = override_get_db

    app.dependency_overrides[
        agendamento_router.validar_tenant_logado
    ] = override_tenant

    app.dependency_overrides[
        agendamento_router.obter_contexto_usuario_logado
    ] = override_contexto

    db = Session()

    try:
        agendamento_a1 = models.Agendamento(
            id=7001,
            barbearia_slug="tenant-a",
            cliente_nome="Cliente A",
            telefone_cliente="81999999991",
            servico="Corte",
            profissional="Profissional A",
            data=date(2026, 10, 1),
            horario="10:00",
            valor=50.0,
            status="concluido",
            codigo_publico="avaliacao-admin-a1",
        )

        agendamento_a2 = models.Agendamento(
            id=7002,
            barbearia_slug="tenant-a",
            cliente_nome="Cliente B",
            telefone_cliente="81999999992",
            servico="Barba",
            profissional="Profissional A",
            data=date(2026, 10, 2),
            horario="11:00",
            valor=40.0,
            status="concluido",
            codigo_publico="avaliacao-admin-a2",
        )

        agendamento_a3 = models.Agendamento(
            id=7003,
            barbearia_slug="tenant-a",
            cliente_nome="Cliente C",
            telefone_cliente="81999999993",
            servico="Corte",
            profissional="Profissional B",
            data=date(2026, 10, 3),
            horario="12:00",
            valor=55.0,
            status="concluido",
            codigo_publico="avaliacao-admin-a3",
        )

        agendamento_b1 = models.Agendamento(
            id=7101,
            barbearia_slug="tenant-b",
            cliente_nome="Cliente Outro Tenant",
            telefone_cliente="81999999994",
            servico="Corte",
            profissional="Profissional X",
            data=date(2026, 10, 4),
            horario="13:00",
            valor=60.0,
            status="concluido",
            codigo_publico="avaliacao-admin-b1",
        )

        db.add_all(
            [
                agendamento_a1,
                agendamento_a2,
                agendamento_a3,
                agendamento_b1,
            ]
        )

        db.flush()

        db.add_all(
            [
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=7001,
                    nota=5,
                    comentario="Excelente atendimento.",
                    criado_em=datetime(
                        2026, 10, 1, 10, 30
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=7002,
                    nota=4,
                    comentario="Muito bom.",
                    criado_em=datetime(
                        2026, 10, 2, 11, 30
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=7003,
                    nota=3,
                    comentario=None,
                    criado_em=datetime(
                        2026, 10, 3, 12, 30
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-b",
                    agendamento_id=7101,
                    nota=1,
                    comentario="Outro tenant.",
                    criado_em=datetime(
                        2026, 10, 4, 13, 30
                    ),
                ),
            ]
        )

        db.commit()
    finally:
        db.close()

    client = TestClient(app)

    yield {
        "client": client,
        "app": app,
        "Session": Session,
    }

    app.dependency_overrides.clear()

    engine.dispose()


def test_resumo_avaliacoes_admin(
    ambiente_avaliacoes_admin,
):
    client = ambiente_avaliacoes_admin["client"]

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["total_avaliacoes"] == 3
    assert dados["nota_media"] == 4.0

    assert dados["distribuicao"] == {
        "1": 0,
        "2": 0,
        "3": 1,
        "4": 1,
        "5": 1,
    }

    assert len(
        dados["comentarios_recentes"]
    ) == 2


def test_resumo_nao_vaza_outro_tenant(
    ambiente_avaliacoes_admin,
):
    client = ambiente_avaliacoes_admin["client"]

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    comentarios = [
        item["comentario"]
        for item in dados["comentarios_recentes"]
    ]

    assert "Outro tenant." not in comentarios
    assert dados["distribuicao"]["1"] == 0


def test_comentarios_recentes_em_ordem(
    ambiente_avaliacoes_admin,
):
    client = ambiente_avaliacoes_admin["client"]

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo"
    )

    assert resposta.status_code == 200

    comentarios = (
        resposta.json()[
            "comentarios_recentes"
        ]
    )

    assert comentarios[0]["nota"] == 4
    assert comentarios[0]["comentario"] == "Muito bom."

    assert comentarios[1]["nota"] == 5
    assert (
        comentarios[1]["comentario"]
        == "Excelente atendimento."
    )


def test_perfil_sem_acesso_recebe_403(
    ambiente_avaliacoes_admin,
):
    client = ambiente_avaliacoes_admin["client"]
    app = ambiente_avaliacoes_admin["app"]

    def contexto_prestador():
        return {
            "papel": "prestador",
            "permissoes": [
                "visualizar_agenda",
            ],
        }

    app.dependency_overrides[
        agendamento_router.obter_contexto_usuario_logado
    ] = contexto_prestador

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo"
    )

    assert resposta.status_code == 403


def test_resumo_vazio(
    ambiente_avaliacoes_admin,
):
    client = ambiente_avaliacoes_admin["client"]
    app = ambiente_avaliacoes_admin["app"]

    def tenant_sem_avaliacoes():
        return "tenant-vazio"

    app.dependency_overrides[
        agendamento_router.validar_tenant_logado
    ] = tenant_sem_avaliacoes

    resposta = client.get(
        "/api/tenant-vazio/admin/avaliacoes/resumo"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["total_avaliacoes"] == 0
    assert dados["nota_media"] == 0

    assert dados["distribuicao"] == {
        "1": 0,
        "2": 0,
        "3": 0,
        "4": 0,
        "5": 0,
    }

    assert dados["comentarios_recentes"] == []
