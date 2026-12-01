"""Integra??o HTTP real com banco SQLite e e-mail simulado."""

from datetime import timedelta
from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    LimiteLoginClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)
from routers import cliente_final_auth_router as router_modulo
from security import gerar_hash_senha
from services import (
    solicitacao_recuperacao_cliente_final_service as solicitacao,
)
from services.recuperacao_senha_cliente_final_service import (
    agora_utc,
)


EMAIL = "cliente@example.com"
SENHA_ANTIGA = "SenhaOriginal2026!"
SENHA_NOVA = "NovaSenhaSegura2026!"
URL = "https://agenda.exemplo.com/recuperar-senha.html"


@pytest.fixture
def ambiente(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    tabelas = [
        ContaClienteFinal.__table__,
        LimiteLoginClienteFinal.__table__,
        TokenRecuperacaoSenhaClienteFinal.__table__,
    ]

    for tabela in tabelas:
        tabela.create(bind=engine)

    with Session(engine) as db:
        momento = agora_utc()

        conta = ContaClienteFinal(
            nome="Cliente Integracao",
            email=EMAIL,
            senha_hash=gerar_hash_senha(SENHA_ANTIGA),
            email_confirmado_em=momento,
            ativo=True,
            criado_em=momento,
            atualizado_em=momento,
        )

        db.add(conta)
        db.commit()

    def fornecer_db():
        with Session(engine) as db:
            yield db

    app = FastAPI()
    app.include_router(router_modulo.router)

    app.dependency_overrides[
        router_modulo.get_db_cliente_final
    ] = fornecer_db

    app.dependency_overrides[
        router_modulo.obter_url_recuperacao_cliente
    ] = lambda: URL

    envio = Mock(return_value={
        "transport": "fake",
        "accepted": True,
    })

    monkeypatch.setattr(
        solicitacao,
        "enviar_email_recuperacao_cliente",
        envio,
    )

    try:
        with TestClient(app) as cliente:
            yield cliente, engine, envio
    finally:
        engine.dispose()


def fazer_login(cliente, senha):
    return cliente.post(
        "/api/cliente-final/login",
        json={
            "email": EMAIL,
            "senha": senha,
        },
    )


def solicitar_link(cliente, email=EMAIL):
    return cliente.post(
        "/api/cliente-final/solicitar-recuperacao",
        json={"email": email},
    )


def extrair_token(envio):
    assert envio.call_count == 1
    token = envio.call_args.kwargs["token"]

    assert isinstance(token, str)
    assert len(token) >= 32

    return token


def redefinir(cliente, token, senha=SENHA_NOVA):
    return cliente.post(
        "/api/cliente-final/redefinir-senha",
        json={
            "token": token,
            "nova_senha": senha,
        },
    )


def test_fluxo_completo_revoga_sessao_antiga(ambiente):
    cliente, engine, envio = ambiente

    login_antigo = fazer_login(cliente, SENHA_ANTIGA)
    assert login_antigo.status_code == 200

    token_jwt_antigo = login_antigo.json()["access_token"]

    resposta = solicitar_link(cliente)
    assert resposta.status_code == 202

    token_recuperacao = extrair_token(envio)

    troca = redefinir(cliente, token_recuperacao)
    assert troca.status_code == 200
    assert troca.json()["senha_redefinida"] is True

    sessao_antiga = cliente.get(
        "/api/cliente-final/me",
        headers={
            "Authorization": f"Bearer {token_jwt_antigo}"
        },
    )

    assert sessao_antiga.status_code == 401

    assert fazer_login(cliente, SENHA_ANTIGA).status_code == 401

    login_novo = fazer_login(cliente, SENHA_NOVA)
    assert login_novo.status_code == 200

    token_jwt_novo = login_novo.json()["access_token"]

    sessao_nova = cliente.get(
        "/api/cliente-final/me",
        headers={
            "Authorization": f"Bearer {token_jwt_novo}"
        },
    )

    assert sessao_nova.status_code == 200

    with Session(engine) as db:
        conta = db.query(ContaClienteFinal).one()
        assert conta.sessao_versao == 1


def test_token_utilizado_nao_pode_ser_reutilizado(ambiente):
    cliente, _, envio = ambiente

    assert solicitar_link(cliente).status_code == 202
    token = extrair_token(envio)

    assert redefinir(cliente, token).status_code == 200
    assert redefinir(cliente, token).status_code == 400


def test_email_desconhecido_nao_emite_token(ambiente):
    cliente, engine, envio = ambiente

    resposta = solicitar_link(
        cliente,
        "desconhecido@example.com",
    )

    assert resposta.status_code == 202
    assert "desconhecido@example.com" not in resposta.text

    envio.assert_not_called()

    with Session(engine) as db:
        quantidade = db.query(
            TokenRecuperacaoSenhaClienteFinal
        ).count()

        assert quantidade == 0


def test_token_expirado_nao_redefine_senha(ambiente):
    cliente, engine, envio = ambiente

    assert solicitar_link(cliente).status_code == 202
    token = extrair_token(envio)

    with Session(engine) as db:
        registro = db.query(
            TokenRecuperacaoSenhaClienteFinal
        ).one()

        registro.expira_em = agora_utc() - timedelta(
            seconds=1
        )
        db.commit()

    assert redefinir(cliente, token).status_code == 400

    assert fazer_login(cliente, SENHA_ANTIGA).status_code == 200


def test_falha_de_envio_nao_expoe_token(ambiente):
    cliente, engine, envio = ambiente

    envio.side_effect = solicitacao.ErroTransporteEmail(
        "Falha simulada."
    )

    resposta = solicitar_link(cliente)

    assert resposta.status_code == 202
    assert EMAIL not in resposta.text

    with Session(engine) as db:
        registro = db.query(
            TokenRecuperacaoSenhaClienteFinal
        ).one()

        assert registro.revogado_em is not None

    assert fazer_login(cliente, SENHA_ANTIGA).status_code == 200


def test_segunda_solicitacao_respeita_intervalo(ambiente):
    cliente, engine, envio = ambiente

    primeira = solicitar_link(cliente)
    segunda = solicitar_link(cliente)

    assert primeira.status_code == 202
    assert segunda.status_code == 202
    assert primeira.json() == segunda.json()

    assert envio.call_count == 1

    with Session(engine) as db:
        assert db.query(
            TokenRecuperacaoSenhaClienteFinal
        ).count() == 1
