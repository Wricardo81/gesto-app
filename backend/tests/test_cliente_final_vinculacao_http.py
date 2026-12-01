"""Testes HTTP reais de vinculacao autenticada."""

from datetime import date, datetime, timezone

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
from security import gerar_hash_senha
from routers import cliente_final_auth_router as modulo
from services.login_cliente_final_service import (
    autenticar_cliente_final,
)
from services.acesso_individual_cliente_service import (
    gerar_credencial_acesso_individual,
)


CHAVE = (
    "chave-segura-exclusiva-para-os-testes-http-de-vinculacao"
)
SENHA = "SenhaSegura2026!"
ROTA = "/api/cliente-final/vincular-agendamento"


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

    momento = datetime.now(timezone.utc).replace(tzinfo=None)

    with Session(engine) as db:
        for email in ("a@example.com", "b@example.com"):
            db.add(
                ContaClienteFinal(
                    nome="Cliente Teste",
                    email=email,
                    senha_hash=gerar_hash_senha(SENHA),
                    email_confirmado_em=momento,
                    ativo=True,
                    criado_em=momento,
                    atualizado_em=momento,
                )
            )

        for tenant, codigo, dia in (
            ("salao-a", "RESERVA-A", 10),
            ("barbearia-b", "RESERVA-B", 11),
        ):
            db.add(
                Agendamento(
                    barbearia_slug=tenant,
                    codigo_publico=codigo,
                    cliente_nome="Cliente Teste",
                    telefone_cliente="81999999999",
                    servico="Corte",
                    data=date(2026, 12, dia),
                    horario="14:00",
                    status="confirmado",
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

    app.dependency_overrides[
        modulo.obter_chave_vinculacao_cliente
    ] = lambda: CHAVE

    try:
        with TestClient(app) as cliente:
            yield cliente, app, engine
    finally:
        engine.dispose()


def obter_jwt(engine, email="a@example.com"):
    with Session(engine) as db:
        return autenticar_cliente_final(
            db=db,
            email=email,
            senha=SENHA,
        )["access_token"]


def obter_prova(
    tenant="salao-a",
    codigo="RESERVA-A",
):
    return gerar_credencial_acesso_individual(
        tenant_slug=tenant,
        codigo_publico=codigo,
        chave_secreta=CHAVE,
    )


def enviar(
    cliente,
    *,
    jwt=None,
    tenant="salao-a",
    codigo="RESERVA-A",
    credencial=None,
):
    headers = {}

    if jwt is not None:
        headers["Authorization"] = f"Bearer {jwt}"

    return cliente.post(
        ROTA,
        headers=headers,
        json={
            "tenant_slug": tenant,
            "codigo_publico": codigo,
            "credencial_individual": (
                credencial
                if credencial is not None
                else obter_prova(tenant, codigo)
            ),
        },
    )


def quantidade(engine):
    with Session(engine) as db:
        return db.query(VinculoContaAgendamento).count()


def test_vinculacao_autenticada_retorna_200(ambiente):
    cliente, _, engine = ambiente

    resposta = enviar(
        cliente,
        jwt=obter_jwt(engine),
    )

    assert resposta.status_code == 200
    assert resposta.json()["vinculado"] is True
    assert quantidade(engine) == 1


def test_sem_jwt_rejeitado(ambiente):
    cliente, _, engine = ambiente

    resposta = enviar(cliente)

    assert resposta.status_code == 401
    assert quantidade(engine) == 0


def test_jwt_invalido_rejeitado(ambiente):
    cliente, _, engine = ambiente

    resposta = enviar(
        cliente,
        jwt="jwt-invalido",
    )

    assert resposta.status_code == 401
    assert quantidade(engine) == 0


def test_credencial_falsa_rejeitada(ambiente):
    cliente, _, engine = ambiente

    resposta = enviar(
        cliente,
        jwt=obter_jwt(engine),
        credencial="credencial-falsa",
    )

    assert resposta.status_code == 403
    assert quantidade(engine) == 0


def test_credencial_de_outro_tenant_rejeitada(ambiente):
    cliente, _, engine = ambiente

    resposta = enviar(
        cliente,
        jwt=obter_jwt(engine),
        credencial=obter_prova(
            "barbearia-b",
            "RESERVA-B",
        ),
    )

    assert resposta.status_code == 403
    assert quantidade(engine) == 0


def test_reserva_ja_vinculada_rejeita_outra_conta(ambiente):
    cliente, _, engine = ambiente

    primeira = enviar(
        cliente,
        jwt=obter_jwt(engine, "a@example.com"),
    )

    segunda = enviar(
        cliente,
        jwt=obter_jwt(engine, "b@example.com"),
    )

    assert primeira.status_code == 200
    assert segunda.status_code == 403
    assert quantidade(engine) == 1


def test_chave_ausente_retorna_503(ambiente):
    cliente, app, engine = ambiente

    app.dependency_overrides[
        modulo.obter_chave_vinculacao_cliente
    ] = lambda: None

    resposta = enviar(
        cliente,
        jwt=obter_jwt(engine),
    )

    assert resposta.status_code == 503
    assert quantidade(engine) == 0


def test_resposta_nao_expoe_credenciais(ambiente):
    cliente, _, engine = ambiente

    prova = obter_prova()
    jwt = obter_jwt(engine)

    resposta = enviar(
        cliente,
        jwt=jwt,
        credencial=prova,
    )

    assert resposta.status_code == 200
    assert prova not in resposta.text
    assert jwt not in resposta.text
    assert CHAVE not in resposta.text



def test_jwt_com_formato_invalido_retorna_401(ambiente):
    cliente, _, engine = ambiente

    resposta = enviar(
        cliente,
        jwt="abc.def.ghi",
    )

    assert resposta.status_code == 401
    assert quantidade(engine) == 0


def test_credencial_invalida_com_jwt_valido_retorna_403(
    ambiente,
):
    cliente, _, engine = ambiente

    resposta = enviar(
        cliente,
        jwt=obter_jwt(engine),
        credencial="credencial-nao-assinada",
    )

    assert resposta.status_code == 403
    assert quantidade(engine) == 0
