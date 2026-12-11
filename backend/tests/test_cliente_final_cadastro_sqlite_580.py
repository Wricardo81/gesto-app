
from sqlalchemy.orm import Session

from models import ContaClienteFinal, TokenConfirmacaoEmailCliente
from routers import cliente_final_auth_router as modulo

from test_cliente_final_cadastro_http import (
    ambiente,
    dados_cadastro,
)


def bloquear_banco_original():
    raise AssertionError(
        "ISOLAMENTO VIOLADO: banco original solicitado."
    )


def test_580_conta_telefone_token_e_email_simulado(
    ambiente,
    monkeypatch,
):
    cliente, engine, envio = ambiente

    assert engine.dialect.name == "sqlite"
    assert "memory" in str(engine.pool).lower() or (
        engine.url.database in (None, "", ":memory:")
    )

    monkeypatch.setattr(
        modulo,
        "SessaoLocal",
        bloquear_banco_original,
    )

    dados = dados_cadastro(
        email="cliente580@example.com",
        telefone="81988887777",
    )

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados,
    )

    assert resposta.status_code == 202

    conteudo = resposta.json()

    assert "mensagem" in conteudo
    assert "token" not in conteudo
    assert "senha" not in conteudo
    assert "senha_hash" not in conteudo
    assert "conta_id" not in conteudo
    assert dados["senha"] not in resposta.text

    with Session(engine) as db:
        contas = db.query(ContaClienteFinal).all()
        tokens = db.query(TokenConfirmacaoEmailCliente).all()

        assert len(contas) == 1
        assert len(tokens) == 1

        conta = contas[0]
        token = tokens[0]

        assert conta.email == dados["email"]
        assert conta.telefone == dados["telefone"]
        assert conta.email_confirmado_em is None
        assert conta.senha_hash != dados["senha"]
        assert token.conta_cliente_id == conta.id
        assert len(token.token_hash) == 64

    envio.assert_called_once()

    argumentos = envio.call_args.kwargs

    assert argumentos["email_destino"] == dados["email"]
    assert argumentos["token"]
    assert argumentos["base_url"]

    # O transporte real foi substituido pelo Mock da fixture.
    assert envio.return_value["accepted"] is True


def test_580_duplicidade_sem_nova_conta(
    ambiente,
    monkeypatch,
):
    cliente, engine, envio = ambiente

    assert engine.dialect.name == "sqlite"

    monkeypatch.setattr(
        modulo,
        "SessaoLocal",
        bloquear_banco_original,
    )

    dados = dados_cadastro(
        email="duplicado580@example.com",
        telefone="81977776666",
    )

    primeira = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados,
    )

    segunda = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados,
    )

    assert primeira.status_code == 202
    assert segunda.status_code == 202
    assert primeira.json() == segunda.json()

    with Session(engine) as db:
        assert db.query(ContaClienteFinal).count() == 1
        assert db.query(
            TokenConfirmacaoEmailCliente
        ).count() == 1

    envio.assert_called_once()


def test_580_telefone_ausente_nao_cria_conta(
    ambiente,
    monkeypatch,
):
    cliente, engine, envio = ambiente

    assert engine.dialect.name == "sqlite"

    monkeypatch.setattr(
        modulo,
        "SessaoLocal",
        bloquear_banco_original,
    )

    dados = dados_cadastro(
        email="semtelefone580@example.com",
    )

    dados.pop("telefone")

    resposta = cliente.post(
        "/api/cliente-final/cadastro",
        json=dados,
    )

    assert resposta.status_code == 422

    with Session(engine) as db:
        assert db.query(ContaClienteFinal).count() == 0
        assert db.query(
            TokenConfirmacaoEmailCliente
        ).count() == 0

    envio.assert_not_called()
