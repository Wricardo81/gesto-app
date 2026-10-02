import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from routers import estoque_router
from security import (
    obter_contexto_usuario_logado,
    validar_tenant_logado,
)


# ==========================================================
# ESTOQUE_HTTP_TESTS_V1
# ==========================================================


@pytest.fixture()
def ambiente_estoque():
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

    models.ProdutoEstoque.__table__.create(
        bind=engine
    )

    models.MovimentacaoEstoque.__table__.create(
        bind=engine
    )

    app = FastAPI()

    app.include_router(
        estoque_router.router
    )

    def override_db():
        db = Session()

        try:
            yield db
        finally:
            db.close()

    def override_tenant():
        return "tenant-a"

    def override_contexto():
        return {
            "sub": "tenant-a",
            "tenant_slug": "tenant-a",
            "email": "gestor@teste.com",
            "nome": "Gestor Teste",
            "papel": "gestor",
            "permissoes": ["*"],
        }

    app.dependency_overrides[
        estoque_router.get_db
    ] = override_db

    app.dependency_overrides[
        validar_tenant_logado
    ] = override_tenant

    app.dependency_overrides[
        obter_contexto_usuario_logado
    ] = override_contexto

    client = TestClient(app)

    yield {
        "client": client,
        "Session": Session,
        "app": app,
    }

    app.dependency_overrides.clear()

    engine.dispose()


def criar_produto(
    client: TestClient,
    nome: str = "Shampoo Profissional",
    quantidade_inicial: float = 10,
    estoque_minimo: float = 3,
):
    resposta = client.post(
        "/api/tenant-a/estoque/produtos",
        json={
            "nome": nome,
            "sku": "SHA-001",
            "unidade": "un",
            "quantidade_inicial": quantidade_inicial,
            "estoque_minimo": estoque_minimo,
        },
    )

    assert resposta.status_code == 200

    return resposta.json()


def test_cadastra_produto_com_saldo_inicial(
    ambiente_estoque,
):
    client = ambiente_estoque["client"]

    produto = criar_produto(
        client
    )

    assert produto["nome"] == (
        "Shampoo Profissional"
    )

    assert produto["quantidade_atual"] == 10.0
    assert produto["estoque_minimo"] == 3.0
    assert produto["estoque_baixo"] is False

    resposta = client.get(
        "/api/tenant-a/estoque/movimentacoes"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["quantidade"] == 1

    movimento = dados["movimentacoes"][0]

    assert movimento["tipo"] == "entrada"
    assert movimento["quantidade"] == 10.0
    assert movimento["saldo_anterior"] == 0.0
    assert movimento["saldo_atual"] == 10.0
    assert movimento["motivo"] == "Estoque inicial"


def test_entrada_e_saida_atualizam_saldo(
    ambiente_estoque,
):
    client = ambiente_estoque["client"]

    produto = criar_produto(
        client,
        quantidade_inicial=10,
    )

    produto_id = produto["id"]

    entrada = client.post(
        (
            f"/api/tenant-a/estoque/produtos/"
            f"{produto_id}/movimentacoes"
        ),
        json={
            "tipo": "entrada",
            "quantidade": 5,
            "motivo": "Compra fornecedor",
        },
    )

    assert entrada.status_code == 200

    assert (
        entrada.json()["produto"]["quantidade_atual"]
        == 15.0
    )

    saida = client.post(
        (
            f"/api/tenant-a/estoque/produtos/"
            f"{produto_id}/movimentacoes"
        ),
        json={
            "tipo": "saida",
            "quantidade": 4,
            "motivo": "Consumo operacional",
        },
    )

    assert saida.status_code == 200

    dados = saida.json()

    assert dados["produto"]["quantidade_atual"] == 11.0
    assert dados["movimentacao"]["saldo_anterior"] == 15.0
    assert dados["movimentacao"]["saldo_atual"] == 11.0


def test_nao_permite_saldo_negativo(
    ambiente_estoque,
):
    client = ambiente_estoque["client"]

    produto = criar_produto(
        client,
        quantidade_inicial=2,
    )

    resposta = client.post(
        (
            f"/api/tenant-a/estoque/produtos/"
            f"{produto['id']}/movimentacoes"
        ),
        json={
            "tipo": "saida",
            "quantidade": 3,
            "motivo": "Tentativa invalida",
        },
    )

    assert resposta.status_code == 422

    assert (
        resposta.json()["detail"]
        == "Saida maior que o saldo disponivel."
    )


def test_alerta_quando_estoque_chega_ao_minimo(
    ambiente_estoque,
):
    client = ambiente_estoque["client"]

    produto = criar_produto(
        client,
        quantidade_inicial=5,
        estoque_minimo=3,
    )

    resposta_saida = client.post(
        (
            f"/api/tenant-a/estoque/produtos/"
            f"{produto['id']}/movimentacoes"
        ),
        json={
            "tipo": "saida",
            "quantidade": 2,
            "motivo": "Uso interno",
        },
    )

    assert resposta_saida.status_code == 200

    assert (
        resposta_saida.json()
        ["produto"]
        ["estoque_baixo"]
        is True
    )

    resposta = client.get(
        "/api/tenant-a/estoque/alertas"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["quantidade"] == 1
    assert dados["produtos"][0]["id"] == produto["id"]


def test_produto_de_outro_tenant_nao_e_movimentado(
    ambiente_estoque,
):
    client = ambiente_estoque["client"]
    Session = ambiente_estoque["Session"]

    db = Session()

    try:
        outro = models.ProdutoEstoque(
            barbearia_slug="tenant-b",
            nome="Produto Tenant B",
            unidade="un",
            quantidade_atual=20,
            estoque_minimo=2,
            ativo=True,
        )

        db.add(outro)
        db.commit()
        db.refresh(outro)

        outro_id = outro.id

    finally:
        db.close()

    resposta = client.post(
        (
            f"/api/tenant-a/estoque/produtos/"
            f"{outro_id}/movimentacoes"
        ),
        json={
            "tipo": "saida",
            "quantidade": 1,
        },
    )

    assert resposta.status_code == 404

    assert (
        resposta.json()["detail"]
        == "Produto de estoque nao encontrado."
    )


def test_lista_somente_produtos_do_tenant(
    ambiente_estoque,
):
    client = ambiente_estoque["client"]
    Session = ambiente_estoque["Session"]

    criar_produto(
        client,
        nome="Produto Tenant A",
    )

    db = Session()

    try:
        db.add(
            models.ProdutoEstoque(
                barbearia_slug="tenant-b",
                nome="Produto Tenant B",
                unidade="un",
                quantidade_atual=99,
                estoque_minimo=1,
                ativo=True,
            )
        )

        db.commit()

    finally:
        db.close()

    resposta = client.get(
        "/api/tenant-a/estoque/produtos"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["quantidade"] == 1

    assert (
        dados["produtos"][0]["nome"]
        == "Produto Tenant A"
    )
