from datetime import timedelta

import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from main import app
from routers import auth_router

from security import (
    gerar_hash_senha,
    verificar_senha,
)


@pytest.fixture()
def ambiente_recuperacao_senha(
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
        models.TokenRecuperacaoSenha.__table__,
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

    def override_get_db():
        db = Session()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[
        auth_router.get_db
    ] = override_get_db

    token_controlado = (
        "token-recuperacao-"
        "teste-0123456789"
    )

    monkeypatch.setattr(
        auth_router.secrets,
        "token_urlsafe",
        lambda tamanho:
            token_controlado,
    )

    db = Session()

    try:
        empresa = models.Barbearia(
            nome="Empresa Auth",
            slug="empresa-auth",
            email="gestor@example.com",
            senha_hash=gerar_hash_senha(
                "SenhaAntiga123"
            ),
            plano_ativo=True,
        )

        db.add(
            empresa
        )

        db.commit()
        db.refresh(
            empresa
        )

        empresa_id = empresa.id

    finally:
        db.close()

    client = TestClient(
        app
    )

    try:
        yield {
            "client": client,
            "Session": Session,
            "token": token_controlado,
            "empresa_id": empresa_id,
        }

    finally:
        app.dependency_overrides.pop(
            auth_router.get_db,
            None,
        )


def test_recuperacao_email_existente_retorna_resposta_generica(
    ambiente_recuperacao_senha,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    resposta = client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "gestor@example.com",
        },
    )

    assert resposta.status_code == 200

    assert (
        resposta.json()["mensagem"]
        == auth_router
        .MENSAGEM_RECUPERACAO_GENERICA
    )


def test_recuperacao_email_inexistente_nao_revela_conta(
    ambiente_recuperacao_senha,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    Session = ambiente_recuperacao_senha[
        "Session"
    ]

    resposta = client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "nao-existe@example.com",
        },
    )

    assert resposta.status_code == 200

    assert (
        resposta.json()["mensagem"]
        == auth_router
        .MENSAGEM_RECUPERACAO_GENERICA
    )

    db = Session()

    try:
        assert (
            db.query(
                models.TokenRecuperacaoSenha
            )
            .count()
            == 0
        )

    finally:
        db.close()


def test_token_salvo_somente_com_hash(
    ambiente_recuperacao_senha,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    Session = ambiente_recuperacao_senha[
        "Session"
    ]

    token = ambiente_recuperacao_senha[
        "token"
    ]

    client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "GESTOR@example.com ",
        },
    )

    db = Session()

    try:
        registro = (
            db.query(
                models.TokenRecuperacaoSenha
            )
            .one()
        )

        assert (
            registro.token_hash
            == auth_router
            .calcular_hash_token_recuperacao(
                token
            )
        )

        assert (
            registro.token_hash
            != token
        )

        assert (
            registro.usado_em
            is None
        )

        assert (
            registro.expira_em
            > registro.criado_em
        )

    finally:
        db.close()


def test_nova_solicitacao_invalida_token_anterior(
    ambiente_recuperacao_senha,
    monkeypatch,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    Session = ambiente_recuperacao_senha[
        "Session"
    ]

    tokens = iter(
        [
            "primeiro-token-seguro",
            "segundo-token-seguro",
        ]
    )

    monkeypatch.setattr(
        auth_router.secrets,
        "token_urlsafe",
        lambda tamanho:
            next(tokens),
    )

    for _ in range(
        2
    ):
        resposta = client.post(
            "/api/auth/recuperar-senha",
            json={
                "email":
                    "gestor@example.com",
            },
        )

        assert resposta.status_code == 200

    db = Session()

    try:
        registros = (
            db.query(
                models.TokenRecuperacaoSenha
            )
            .order_by(
                models.TokenRecuperacaoSenha.id
            )
            .all()
        )

        assert len(registros) == 2

        assert (
            registros[0].usado_em
            is not None
        )

        assert (
            registros[1].usado_em
            is None
        )

    finally:
        db.close()


def test_reset_valido_altera_senha_e_invalida_token(
    ambiente_recuperacao_senha,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    Session = ambiente_recuperacao_senha[
        "Session"
    ]

    token = ambiente_recuperacao_senha[
        "token"
    ]

    client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "gestor@example.com",
        },
    )

    resposta = client.post(
        "/api/auth/redefinir-senha",
        json={
            "token":
                token,

            "nova_senha":
                "NovaSenhaSegura123",
        },
    )

    assert resposta.status_code == 200

    db = Session()

    try:
        empresa = (
            db.query(
                models.Barbearia
            )
            .filter(
                models.Barbearia.id
                == ambiente_recuperacao_senha[
                    "empresa_id"
                ]
            )
            .one()
        )

        registro = (
            db.query(
                models.TokenRecuperacaoSenha
            )
            .one()
        )

        assert verificar_senha(
            "NovaSenhaSegura123",
            empresa.senha_hash,
        )

        assert (
            registro.usado_em
            is not None
        )

    finally:
        db.close()


def test_token_nao_pode_ser_reutilizado(
    ambiente_recuperacao_senha,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    token = ambiente_recuperacao_senha[
        "token"
    ]

    client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "gestor@example.com",
        },
    )

    primeira = client.post(
        "/api/auth/redefinir-senha",
        json={
            "token":
                token,

            "nova_senha":
                "NovaSenhaSegura123",
        },
    )

    assert primeira.status_code == 200

    segunda = client.post(
        "/api/auth/redefinir-senha",
        json={
            "token":
                token,

            "nova_senha":
                "OutraSenhaSegura123",
        },
    )

    assert segunda.status_code == 400


def test_token_expirado_e_rejeitado(
    ambiente_recuperacao_senha,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    Session = ambiente_recuperacao_senha[
        "Session"
    ]

    token = ambiente_recuperacao_senha[
        "token"
    ]

    client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "gestor@example.com",
        },
    )

    db = Session()

    try:
        registro = (
            db.query(
                models.TokenRecuperacaoSenha
            )
            .one()
        )

        registro.expira_em = (
            auth_router
            .agora_utc_sem_timezone()
            - timedelta(
                minutes=1
            )
        )

        db.commit()

    finally:
        db.close()

    resposta = client.post(
        "/api/auth/redefinir-senha",
        json={
            "token":
                token,

            "nova_senha":
                "NovaSenhaSegura123",
        },
    )

    assert resposta.status_code == 400


def test_nova_senha_curta_e_rejeitada(
    ambiente_recuperacao_senha,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    token = ambiente_recuperacao_senha[
        "token"
    ]

    client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "gestor@example.com",
        },
    )

    resposta = client.post(
        "/api/auth/redefinir-senha",
        json={
            "token":
                token,

            "nova_senha":
                "1234567",
        },
    )

    assert resposta.status_code == 422



def test_recuperacao_conta_existente_dispara_entrega_email(
    ambiente_recuperacao_senha,
    monkeypatch,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    chamadas = []

    def enviar_fake(
        *,
        email_destino,
        token,
    ):
        chamadas.append(
            {
                "email":
                    email_destino,

                "token":
                    token,
            }
        )

        return {
            "accepted":
                True,
        }

    monkeypatch.setattr(
        auth_router,
        "enviar_email_recuperacao_senha",
        enviar_fake,
    )

    resposta = client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "GESTOR@example.com ",
        },
    )

    assert resposta.status_code == 200

    assert (
        resposta.json()
        == {
            "mensagem":
                auth_router
                .MENSAGEM_RECUPERACAO_GENERICA,
        }
    )

    assert len(chamadas) == 1

    assert (
        chamadas[0]["email"]
        == "gestor@example.com"
    )

    assert (
        chamadas[0]["token"]
        == ambiente_recuperacao_senha[
            "token"
        ]
    )


def test_recuperacao_conta_inexistente_nao_dispara_email(
    ambiente_recuperacao_senha,
    monkeypatch,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    chamadas = []

    def enviar_fake(
        **kwargs,
    ):
        chamadas.append(
            kwargs
        )

    monkeypatch.setattr(
        auth_router,
        "enviar_email_recuperacao_senha",
        enviar_fake,
    )

    resposta = client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "ninguem@example.com",
        },
    )

    assert resposta.status_code == 200

    assert (
        resposta.json()
        == {
            "mensagem":
                auth_router
                .MENSAGEM_RECUPERACAO_GENERICA,
        }
    )

    assert chamadas == []


def test_falha_de_email_nao_revela_existencia_da_conta(
    ambiente_recuperacao_senha,
    monkeypatch,
):
    client = ambiente_recuperacao_senha[
        "client"
    ]

    def falhar_email(
        **kwargs,
    ):
        raise RuntimeError(
            "falha simulada"
        )

    monkeypatch.setattr(
        auth_router,
        "enviar_email_recuperacao_senha",
        falhar_email,
    )

    resposta = client.post(
        "/api/auth/recuperar-senha",
        json={
            "email":
                "gestor@example.com",
        },
    )

    assert resposta.status_code == 200

    assert (
        resposta.json()
        == {
            "mensagem":
                auth_router
                .MENSAGEM_RECUPERACAO_GENERICA,
        }
    )
