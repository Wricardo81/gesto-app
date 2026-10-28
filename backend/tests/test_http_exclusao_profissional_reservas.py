from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

import models
from main import app
from routers import profissional_router
from security import (
    obter_usuario_logado,
    obter_contexto_usuario_logado,
)


TENANT_A = "homolog-http-prof-a"
TENANT_B = "homolog-http-prof-b"


@pytest.fixture
def ambiente():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def habilitar_foreign_keys(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    models.Base.metadata.create_all(
        engine,
        tables=[
            models.ServicoBarbearia.__table__,
            models.Profissional.__table__,
            models.ServicoProfissional.__table__,
            models.Agendamento.__table__,
        ],
    )

    def get_db_teste():
        with Session(engine) as db:
            yield db

    anterior_db = app.dependency_overrides.get(
        profissional_router.get_db
    )

    anterior_usuario = app.dependency_overrides.get(
        obter_usuario_logado
    )

    app.dependency_overrides[
        profissional_router.get_db
    ] = get_db_teste

    app.dependency_overrides[
        obter_usuario_logado
    ] = lambda: TENANT_A

    anterior_contexto = app.dependency_overrides.get(
        obter_contexto_usuario_logado
    )
    app.dependency_overrides[
        obter_contexto_usuario_logado
    ] = lambda: {
        "tenant_slug": TENANT_A,
        "papel": "gestor",
    }

    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        if anterior_db is None:
            app.dependency_overrides.pop(
                profissional_router.get_db, None
            )
        else:
            app.dependency_overrides[
                profissional_router.get_db
            ] = anterior_db

        if anterior_usuario is None:
            app.dependency_overrides.pop(
                obter_usuario_logado, None
            )
        else:
            app.dependency_overrides[
                obter_usuario_logado
            ] = anterior_usuario

        if anterior_contexto is None:
            app.dependency_overrides.pop(
                obter_contexto_usuario_logado, None
            )
        else:
            app.dependency_overrides[
                obter_contexto_usuario_logado
            ] = anterior_contexto
        engine.dispose()


def criar_profissional(engine, tenant, nome):
    with Session(engine) as db:
        servico = models.ServicoBarbearia(
            barbearia_slug=tenant,
            nome="Servico Teste",
            preco=50,
            duracao=30,
        )

        profissional = models.Profissional(
            barbearia_slug=tenant,
            nome=nome,
            comissao_tipo="nenhuma",
            comissao_valor=0,
        )

        db.add_all([servico, profissional])
        db.flush()

        profissional_id = profissional.id

        db.add(
            models.ServicoProfissional(
                barbearia_slug=tenant,
                servico_id=servico.id,
                profissional_id=profissional_id,
            )
        )

        db.commit()

        return profissional_id


def criar_reserva(engine, tenant, nome, status):
    with Session(engine) as db:
        reserva = models.Agendamento(
            barbearia_slug=tenant,
            cliente_nome="Cliente Teste",
            servico="Servico Teste",
            profissional=nome,
            data=date.today() + timedelta(days=10),
            horario="10:00",
            status=status,
            telefone_cliente="81999999999",
        )

        db.add(reserva)
        db.commit()

        return reserva.id


def test_http_bloqueia_exclusao_com_reserva_futura(ambiente):
    client, engine = ambiente

    profissional_id = criar_profissional(
        engine, TENANT_A, "Profissional Ativo"
    )

    criar_reserva(
        engine, TENANT_A, "Profissional Ativo", "confirmado"
    )

    resposta = client.delete(
        f"/api/{TENANT_A}/profissionais/{profissional_id}"
    )

    assert resposta.status_code == 409

    with Session(engine) as db:
        assert db.get(models.Profissional, profissional_id) is not None
        assert db.query(models.ServicoProfissional).count() == 1
        assert db.query(models.Agendamento).count() == 1


def test_http_permite_exclusao_apos_cancelamento(ambiente):
    client, engine = ambiente

    profissional_id = criar_profissional(
        engine, TENANT_A, "Profissional Cancelado"
    )

    reserva_id = criar_reserva(
        engine, TENANT_A, "Profissional Cancelado", "cancelado"
    )

    resposta = client.delete(
        f"/api/{TENANT_A}/profissionais/{profissional_id}"
    )

    assert resposta.status_code == 200
    assert resposta.json() is True

    with Session(engine) as db:
        assert db.get(models.Profissional, profissional_id) is None
        assert db.query(models.ServicoProfissional).count() == 0

        reserva = db.get(models.Agendamento, reserva_id)
        assert reserva is not None
        assert reserva.status == "cancelado"


def test_http_recusa_exclusao_de_outro_tenant(ambiente):
    client, engine = ambiente

    profissional_id = criar_profissional(
        engine, TENANT_B, "Profissional Outro Tenant"
    )

    resposta = client.delete(
        f"/api/{TENANT_B}/profissionais/{profissional_id}"
    )

    assert resposta.status_code == 403

    with Session(engine) as db:
        assert db.get(models.Profissional, profissional_id) is not None
        assert db.query(models.ServicoProfissional).count() == 1


def test_http_recusa_requisicao_sem_autenticacao(ambiente):
    client, engine = ambiente

    profissional_id = criar_profissional(
        engine, TENANT_A, "Profissional Protegido"
    )

    # Remove somente a simulacao de identidade.
    # O mecanismo de autenticacao real volta a ser exigido.
    app.dependency_overrides.pop(
        obter_usuario_logado, None
    )

    resposta = client.delete(
        f"/api/{TENANT_A}/profissionais/{profissional_id}"
    )

    assert resposta.status_code in (401, 403)

    with Session(engine) as db:
        assert db.get(models.Profissional, profissional_id) is not None
        assert db.query(models.ServicoProfissional).count() == 1