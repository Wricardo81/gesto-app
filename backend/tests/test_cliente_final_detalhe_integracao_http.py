"""Testes HTTP de detalhes com JWT e SQLite reais."""

import pytest
from sqlalchemy.orm import Session

from models import Agendamento, ContaClienteFinal

from test_cliente_final_listagem_integracao_http import (
    ambiente,
    jwt,
)


ROTA = "/api/cliente-final/agendamentos"


def reserva_id(engine, codigo):
    with Session(engine) as db:
        return (
            db.query(Agendamento)
            .filter_by(codigo_publico=codigo)
            .one()
            .id
        )


def consultar(
    cliente,
    identificador,
    *,
    token=None,
    tenant="salao-a",
):
    headers = {}

    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    return cliente.get(
        f"{ROTA}/{identificador}",
        headers=headers,
        params={"tenant_slug": tenant},
    )


def test_reserva_propria_retorna_200(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        reserva_id(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 200
    assert resposta.json()["codigo_publico"] == "RESERVA-A1"


def test_reserva_de_terceiro_retorna_404(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        reserva_id(engine, "RESERVA-B1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 404


def test_reserva_sem_vinculo_retorna_404(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        reserva_id(engine, "RESERVA-SEM-DONO"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 404


def test_tenant_incorreto_retorna_404(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        reserva_id(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
        tenant="barbearia-b",
    )

    assert resposta.status_code == 404


def test_reserva_inexistente_tem_mesmo_404(ambiente):
    cliente, engine = ambiente

    token = jwt(engine, "cliente-a@example.com")

    terceiro = consultar(
        cliente,
        reserva_id(engine, "RESERVA-B1"),
        token=token,
    )

    inexistente = consultar(
        cliente,
        999999,
        token=token,
    )

    assert terceiro.status_code == 404
    assert inexistente.status_code == 404
    assert terceiro.json() == inexistente.json()


def test_sessao_ausente_ou_invalida_retorna_401(ambiente):
    cliente, engine = ambiente
    identificador = reserva_id(engine, "RESERVA-A1")

    ausente = consultar(cliente, identificador)
    invalida = consultar(
        cliente,
        identificador,
        token="jwt-invalido",
    )

    assert ausente.status_code == 401
    assert invalida.status_code == 401


def test_dados_internos_nao_sao_expostos(ambiente):
    cliente, engine = ambiente

    resposta = consultar(
        cliente,
        reserva_id(engine, "RESERVA-A1"),
        token=jwt(engine, "cliente-a@example.com"),
    )

    assert resposta.status_code == 200

    assert set(resposta.json()) == {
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

    assert "DADO INTERNO SIGILOSO" not in resposta.text
    assert "telefone_cliente" not in resposta.text
    assert "conta_cliente_id" not in resposta.text


def test_parametros_invalidos_retorna_422(ambiente):
    cliente, engine = ambiente
    token = jwt(engine, "cliente-a@example.com")

    identificador = consultar(
        cliente,
        0,
        token=token,
    )

    tenant_vazio = consultar(
        cliente,
        1,
        token=token,
        tenant="",
    )

    assert identificador.status_code == 422
    assert tenant_vazio.status_code == 422


def test_conta_desativada_nao_acessa_detalhe(ambiente):
    cliente, engine = ambiente
    token = jwt(engine, "cliente-a@example.com")

    identificador = reserva_id(engine, "RESERVA-A1")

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
        identificador,
        token=token,
    )

    assert resposta.status_code == 401
