
import pytest
from fastapi import FastAPI
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from routers import cliente_final_auth_router as modulo


class BancoProibido:
    def __getattr__(self, nome):
        raise AssertionError(
            "Acesso ao banco proibido: " + nome
        )


@pytest.fixture
def cliente():
    app = FastAPI(
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    app.include_router(modulo.router)

    rotas = [
        rota for rota in app.router.routes
        if isinstance(rota, APIRoute)
        and rota.path == "/api/cliente-final/cadastro"
        and rota.methods == {"POST"}
    ]

    assert len(rotas) == 1
    app.router.routes[:] = rotas

    def banco_ficticio():
        yield BancoProibido()

    app.dependency_overrides[
        modulo.get_db_cliente_final
    ] = banco_ficticio

    app.dependency_overrides[
        modulo.obter_url_confirmacao_cliente
    ] = lambda: (
        "http://127.0.0.1:5500/"
        "cliente-confirmar-email.html"
    )

    with TestClient(app) as client:
        yield client


def dados():
    return {
        "nome": "Cliente Teste",
        "email": "cadastro578@example.com",
        "senha": "SenhaSegura578!",
        "telefone": "81999998888",
    }


@pytest.mark.parametrize(
    "telefone",
    [
        "",
        "123",
        "   ",
        "telefone-invalido",
    ],
)
def test_telefone_invalido(cliente, telefone):
    payload = dados()
    payload["telefone"] = telefone

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=payload,
    )

    assert resposta.status_code == 422
    assert "access_token" not in resposta.text


def test_telefone_ausente(cliente):
    payload = dados()
    payload.pop("telefone")

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=payload,
    )

    assert resposta.status_code == 422


def test_telefone_nulo(cliente):
    payload = dados()
    payload["telefone"] = None

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=payload,
    )

    assert resposta.status_code == 422
