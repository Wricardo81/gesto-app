"""HTTP real: reservas visiveis somente para o proprietario."""

from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    Agendamento,
    VinculoContaAgendamento,
)
from routers import cliente_final_auth_router as modulo
from security import gerar_hash_senha
from services.login_cliente_final_service import (
    autenticar_cliente_final,
)


ROTA = "/api/cliente-final/agendamentos"
SENHA = "SenhaSegura2026!"


@pytest.fixture
def ambiente():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def ativar_fks(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Dependencias estruturais do modelo Agendamento.
    with engine.begin() as conexao:
        conexao.exec_driver_sql(
            "CREATE TABLE profissionais "
            "(id INTEGER PRIMARY KEY)"
        )
        conexao.exec_driver_sql(
            "CREATE TABLE servicos "
            "(id INTEGER PRIMARY KEY)"
        )

    for tabela in (
        ContaClienteFinal.__table__,
        Agendamento.__table__,
        VinculoContaAgendamento.__table__,
    ):
        tabela.create(bind=engine)

    momento = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    with Session(engine) as db:
        contas = {}

        for email in (
            "cliente-a@example.com",
            "cliente-b@example.com",
            "sem-reservas@example.com",
        ):
            conta = ContaClienteFinal(
                nome="Cliente de Teste",
                email=email,
                telefone="81999999999",
                senha_hash=gerar_hash_senha(SENHA),
                email_confirmado_em=momento,
                ativo=True,
                criado_em=momento,
                atualizado_em=momento,
            )

            db.add(conta)
            db.flush()
            contas[email] = conta.id

        reservas = {}

        for tenant, codigo, dia in (
            ("salao-a", "RESERVA-A1", 10),
            ("barbearia-b", "RESERVA-A2", 11),
            ("salao-a", "RESERVA-B1", 12),
            ("salao-a", "RESERVA-SEM-DONO", 13),
        ):
            reserva = Agendamento(
                barbearia_slug=tenant,
                codigo_publico=codigo,
                cliente_nome="Mesmo Nome",
                telefone_cliente="81999999999",
                servico="Corte",
                profissional="Profissional Teste",
                data=date.today() + timedelta(days=dia),
                horario="14:00",
                status="confirmado",
                valor=50.0,
                observacao_interna="DADO INTERNO SIGILOSO",
            )

            db.add(reserva)
            db.flush()
            reservas[codigo] = reserva.id

        for email, codigo in (
            ("cliente-a@example.com", "RESERVA-A1"),
            ("cliente-a@example.com", "RESERVA-A2"),
            ("cliente-b@example.com", "RESERVA-B1"),
        ):
            db.add(
                VinculoContaAgendamento(
                    conta_cliente_id=contas[email],
                    agendamento_id=reservas[codigo],
                    origem_comprovacao="credencial_individual",
                    vinculado_em=momento,
                )
            )

        db.commit()

    def fornecer_db():
        with Session(engine) as db:
            yield db

    app = FastAPI()
    app.include_router(modulo.router)

    app.dependency_overrides[
        modulo.get_db_cliente_final
    ] = fornecer_db

    try:
        with TestClient(app) as cliente:
            yield cliente, engine
    finally:
        engine.dispose()


def jwt(engine, email):
    with Session(engine) as db:
        resultado = autenticar_cliente_final(
            db=db,
            email=email,
            senha=SENHA,
        )
        return resultado["access_token"]


def consultar(
    cliente,
    *,
    token=None,
    tenant=None,
):
    headers = {}

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    params = (
        {"tenant_slug": tenant}
        if tenant is not None
        else None
    )

    return cliente.get(
        ROTA,
        headers=headers,
        params=params,
    )


def codigos(resposta):
    return {
        item["codigo_publico"]
        for item in resposta.json()["agendamentos"]
    }


def test_conta_a_visualiza_reservas_de_dois_tenants(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 2
    assert codigos(resposta) == {
        "RESERVA-A1",
        "RESERVA-A2",
    }


def test_conta_b_nao_acessa_reservas_da_conta_a(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        token=jwt(engine, "cliente-b@example.com"),
    )

    assert resposta.status_code == 200
    assert codigos(resposta) == {"RESERVA-B1"}
    assert "RESERVA-A1" not in codigos(resposta)


def test_telefone_e_nome_iguais_nao_concedem_acesso(
    ambiente,
):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 200
    assert "RESERVA-B1" not in codigos(resposta)
    assert "RESERVA-SEM-DONO" not in codigos(resposta)


def test_filtro_tenant_preserva_isolamento(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        token=jwt(engine, "cliente-a@example.com"),
        tenant="salao-a",
    )

    assert resposta.status_code == 200
    assert codigos(resposta) == {"RESERVA-A1"}


def test_filtro_nao_permite_acessar_reserva_de_terceiro(
    ambiente,
):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        token=jwt(engine, "cliente-b@example.com"),
        tenant="barbearia-b",
    )

    assert resposta.status_code == 200
    assert resposta.json() == {
        "agendamentos": [],
        "total": 0,
    }


def test_conta_sem_vinculos_recebe_lista_vazia(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        token=jwt(engine, "sem-reservas@example.com"),
    )

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 0
    assert resposta.json()["agendamentos"] == []


def test_requisicao_sem_jwt_retorna_401(ambiente):
    cliente, _ = ambiente

    resposta = consultar(cliente)

    assert resposta.status_code == 401


def test_jwt_malformado_retorna_401(ambiente):
    cliente, _ = ambiente

    resposta = consultar(
        cliente,
        token="jwt-invalido",
    )

    assert resposta.status_code == 401


def test_resposta_nao_expoe_dados_internos(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 200

    corpo = resposta.text

    assert "DADO INTERNO SIGILOSO" not in corpo
    assert "telefone_cliente" not in corpo
    assert "senha_hash" not in corpo
    assert "conta_cliente_id" not in corpo

    for reserva in resposta.json()["agendamentos"]:
        assert set(reserva) == {
            "id",
            "codigo_publico",
            "tenant_slug",
            "servico",
            "profissional",
            "data",
            "horario",
            "status",
            "valor",
        }


def test_desativar_conta_invalida_sessao(ambiente):
    cliente, engine = ambiente

    token = jwt(engine, "cliente-a@example.com")

    with Session(engine) as db:
        conta = (
            db.query(ContaClienteFinal)
            .filter_by(email="cliente-a@example.com")
            .one()
        )
        conta.ativo = False
        db.commit()

    resposta = consultar(
        cliente,
        token=token,
    )

    assert resposta.status_code == 401



def test_paginacao_primeira_pagina(ambiente):
    cliente, engine = ambiente

    resposta = cliente.get(
        ROTA,
        headers={
            "Authorization": (
                "Bearer " + jwt(engine, "cliente-a@example.com")
            )
        },
        params={"limite": 1, "deslocamento": 0},
    )

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 1
    assert codigos(resposta) == {"RESERVA-A2"}


def test_paginacao_segunda_pagina(ambiente):
    cliente, engine = ambiente

    resposta = cliente.get(
        ROTA,
        headers={
            "Authorization": (
                "Bearer " + jwt(engine, "cliente-a@example.com")
            )
        },
        params={"limite": 1, "deslocamento": 1},
    )

    assert resposta.status_code == 200
    assert resposta.json()["total"] == 1
    assert codigos(resposta) == {"RESERVA-A1"}


def test_paginacao_fora_do_intervalo_retorna_vazio(ambiente):
    cliente, engine = ambiente

    resposta = cliente.get(
        ROTA,
        headers={
            "Authorization": (
                "Bearer " + jwt(engine, "cliente-a@example.com")
            )
        },
        params={"limite": 1, "deslocamento": 99},
    )

    assert resposta.status_code == 200
    assert resposta.json() == {
        "agendamentos": [],
        "total": 0,
    }


@pytest.mark.parametrize(
    "parametros",
    [
        {"limite": 0},
        {"limite": 101},
        {"deslocamento": -1},
        {"deslocamento": 10001},
        {"limite": "invalido"},
    ],
)
def test_paginacao_invalida_retorna_422(
    ambiente,
    parametros,
):
    cliente, engine = ambiente

    resposta = cliente.get(
        ROTA,
        headers={
            "Authorization": (
                "Bearer " + jwt(engine, "cliente-a@example.com")
            )
        },
        params=parametros,
    )

    assert resposta.status_code == 422


def test_paginacao_nao_quebra_isolamento(ambiente):
    cliente, engine = ambiente

    resposta = cliente.get(
        ROTA,
        headers={
            "Authorization": (
                "Bearer " + jwt(engine, "cliente-b@example.com")
            )
        },
        params={
            "limite": 1,
            "deslocamento": 0,
            "tenant_slug": "salao-a",
        },
    )

    assert resposta.status_code == 200
    assert codigos(resposta) == {"RESERVA-B1"}
    assert "RESERVA-A1" not in resposta.text
