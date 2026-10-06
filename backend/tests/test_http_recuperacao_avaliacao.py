from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from main import app
from routers import agendamento_router, cliente_router
from security import criar_token_acesso


@pytest.fixture()
def ambiente_recuperacao_avaliacao():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    models.Agendamento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.AvaliacaoAtendimento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.InteracaoClienteCRM.__table__.create(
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

    app.dependency_overrides[
        cliente_router.get_db
    ] = override_get_db

    db = Session()

    try:
        agendamento_um = models.Agendamento(
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Insatisfeito",
            telefone_cliente="(81) 99999-1111",
            servico="Corte",
            profissional="Ana",
            data=date(2026, 10, 1),
            horario="10:00",
            valor=80,
            status="concluido",
        )

        agendamento_dois = models.Agendamento(
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Critico",
            telefone_cliente="(81) 99999-2222",
            servico="Barba",
            profissional="Bruno",
            data=date(2026, 10, 2),
            horario="11:00",
            valor=60,
            status="concluido",
        )

        agendamento_ok = models.Agendamento(
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Satisfeito",
            telefone_cliente="(81) 99999-3333",
            servico="Corte",
            profissional="Ana",
            data=date(2026, 10, 3),
            horario="12:00",
            valor=90,
            status="concluido",
        )

        outro_tenant = models.Agendamento(
            barbearia_slug="tenant-b",
            cliente_nome="Outro Tenant",
            telefone_cliente="(81) 98888-9999",
            servico="Corte",
            profissional="Carlos",
            data=date(2026, 10, 4),
            horario="13:00",
            valor=70,
            status="concluido",
        )

        db.add_all(
            [
                agendamento_um,
                agendamento_dois,
                agendamento_ok,
                outro_tenant,
            ]
        )

        db.flush()

        db.add_all(
            [
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=agendamento_um.id,
                    nota=2,
                    comentario="Atendimento demorou.",
                    criado_em=datetime(
                        2026, 10, 6, 9, 0
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=agendamento_dois.id,
                    nota=1,
                    comentario="Nao gostei.",
                    criado_em=datetime(
                        2026, 10, 6, 10, 0
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=agendamento_ok.id,
                    nota=5,
                    comentario="Excelente.",
                    criado_em=datetime(
                        2026, 10, 6, 8, 0
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-b",
                    agendamento_id=outro_tenant.id,
                    nota=1,
                    comentario="Nao pode vazar.",
                    criado_em=datetime(
                        2026, 10, 6, 11, 0
                    ),
                ),
            ]
        )

        db.commit()

    finally:
        db.close()

    client = TestClient(app)

    try:
        yield {
            "client": client,
            "Session": Session,
        }
    finally:
        app.dependency_overrides.pop(
            agendamento_router.get_db,
            None,
        )

        app.dependency_overrides.pop(
            cliente_router.get_db,
            None,
        )


def token(
    tenant="tenant-a",
    papel="gestor",
    permissoes=None,
):
    if permissoes is None:
        permissoes = ["*"]

    return criar_token_acesso(
        {
            "sub": tenant,
            "tenant_slug": tenant,
            "role": "tenant_admin",
            "papel": papel,
            "permissoes": permissoes,
            "nome": "Gestor Teste",
            "email": "gestor@teste.com",
        }
    )


def headers(**kwargs):
    return {
        "Authorization":
            f"Bearer {token(**kwargs)}"
    }


def test_resumo_lista_apenas_notas_um_e_dois(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    fila = dados["recuperacoes_prioritarias"]

    assert len(fila) == 2

    assert {
        item["nota"]
        for item in fila
    } == {1, 2}

    assert {
        item["cliente_nome"]
        for item in fila
    } == {
        "Cliente Insatisfeito",
        "Cliente Critico",
    }

    assert {
        item["telefone_cliente"]
        for item in fila
    } == {
        "81999991111",
        "81999992222",
    }


def test_resumo_nao_vaza_outro_tenant(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta.status_code == 200

    fila = resposta.json()[
        "recuperacoes_prioritarias"
    ]

    assert all(
        item["cliente_nome"] != "Outro Tenant"
        for item in fila
    )

    assert all(
        item["comentario"] != "Nao pode vazar."
        for item in fila
    )


def test_crm_aceita_recuperacao_avaliacao(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.post(
        (
            "/api/tenant-a/admin/clientes/"
            "81999991111/interacoes"
        ),
        headers=headers(),
        json={
            "tipo": "recuperacao_avaliacao",
            "cliente_nome":
                "Cliente Insatisfeito",
        },
    )

    assert resposta.status_code == 201

    interacao = resposta.json()["interacao"]

    assert (
        interacao["tipo"]
        == "recuperacao_avaliacao"
    )

    assert interacao["canal"] == "whatsapp"
    assert interacao["usuario_papel"] == "gestor"


def test_crm_mantem_rejeicao_de_tipo_invalido(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.post(
        (
            "/api/tenant-a/admin/clientes/"
            "81999991111/interacoes"
        ),
        headers=headers(),
        json={
            "tipo": "tipo_invalido",
        },
    )

    assert resposta.status_code == 422


def test_prestador_sem_permissao_nao_registra_recuperacao(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.post(
        (
            "/api/tenant-a/admin/clientes/"
            "81999991111/interacoes"
        ),
        headers=headers(
            papel="prestador",
            permissoes=[],
        ),
        json={
            "tipo": "recuperacao_avaliacao",
        },
    )

    assert resposta.status_code == 403
