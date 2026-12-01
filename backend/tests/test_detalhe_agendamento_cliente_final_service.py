"""Testes reais da consulta individual de reservas."""

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    Agendamento,
    VinculoContaAgendamento,
)
from security import gerar_hash_senha
from services.login_cliente_final_service import (
    autenticar_cliente_final,
)
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)
from services.detalhe_agendamento_cliente_final_service import (
    AgendamentoClienteNaoEncontrado,
    obter_detalhe_agendamento_cliente_final,
)


SENHA = "SenhaSegura2026!"


@pytest.fixture
def ambiente():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def ativar_fks(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as conexao:
        conexao.exec_driver_sql(
            "CREATE TABLE profissionais (id INTEGER PRIMARY KEY)"
        )
        conexao.exec_driver_sql(
            "CREATE TABLE servicos (id INTEGER PRIMARY KEY)"
        )

    for tabela in (
        ContaClienteFinal.__table__,
        Agendamento.__table__,
        VinculoContaAgendamento.__table__,
    ):
        tabela.create(bind=engine)

    try:
        with Session(engine) as db:
            agora = datetime.now(timezone.utc).replace(tzinfo=None)
            contas = {}
            reservas = {}

            for email in ("a@example.com", "b@example.com"):
                conta = ContaClienteFinal(
                    nome="Mesmo Nome",
                    email=email,
                    telefone="81999999999",
                    senha_hash=gerar_hash_senha(SENHA),
                    email_confirmado_em=agora,
                    ativo=True,
                    criado_em=agora,
                    atualizado_em=agora,
                )
                db.add(conta)
                db.flush()
                contas[email] = conta.id

            for tenant, codigo, dia in (
                ("salao-a", "RESERVA-A", 10),
                ("barbearia-b", "RESERVA-B", 11),
                ("salao-a", "RESERVA-SEM-VINCULO", 12),
            ):
                reserva = Agendamento(
                    barbearia_slug=tenant,
                    codigo_publico=codigo,
                    cliente_nome="Mesmo Nome",
                    telefone_cliente="81999999999",
                    servico="Corte",
                    profissional="Profissional Teste",
                    data=date(2026, 12, dia),
                    horario="14:00",
                    status="confirmado",
                    valor=50.0,
                    observacao_interna="INFORMACAO CONFIDENCIAL",
                )
                db.add(reserva)
                db.flush()
                reservas[codigo] = reserva.id

            for email, codigo in (
                ("a@example.com", "RESERVA-A"),
                ("b@example.com", "RESERVA-B"),
            ):
                db.add(
                    VinculoContaAgendamento(
                        conta_cliente_id=contas[email],
                        agendamento_id=reservas[codigo],
                        origem_comprovacao="credencial_individual",
                        vinculado_em=agora,
                    )
                )

            db.commit()
            yield db, reservas

    finally:
        engine.dispose()


def token(db, email):
    return autenticar_cliente_final(
        db=db,
        email=email,
        senha=SENHA,
    )["access_token"]


def consultar(
    db,
    reservas,
    *,
    email="a@example.com",
    tenant="salao-a",
    codigo="RESERVA-A",
    jwt=None,
):
    return obter_detalhe_agendamento_cliente_final(
        db=db,
        token_sessao=jwt if jwt is not None else token(db, email),
        tenant_slug=tenant,
        agendamento_id=reservas[codigo],
    )


def test_cliente_consulta_reserva_propria(ambiente):
    db, reservas = ambiente

    detalhe = consultar(db, reservas)

    assert detalhe["codigo_publico"] == "RESERVA-A"
    assert detalhe["tenant_slug"] == "salao-a"
    assert detalhe["status"] == "confirmado"


def test_reserva_de_outra_conta_e_negada(ambiente):
    db, reservas = ambiente

    with pytest.raises(AgendamentoClienteNaoEncontrado):
        consultar(
            db, reservas,
            tenant="barbearia-b",
            codigo="RESERVA-B",
        )


def test_tenant_errado_e_negado(ambiente):
    db, reservas = ambiente

    with pytest.raises(AgendamentoClienteNaoEncontrado):
        consultar(
            db, reservas,
            tenant="barbearia-b",
            codigo="RESERVA-A",
        )


def test_reserva_sem_vinculo_e_negada(ambiente):
    db, reservas = ambiente

    with pytest.raises(AgendamentoClienteNaoEncontrado):
        consultar(
            db, reservas,
            codigo="RESERVA-SEM-VINCULO",
        )


def test_reserva_inexistente_e_negada(ambiente):
    db, _ = ambiente

    with pytest.raises(AgendamentoClienteNaoEncontrado):
        obter_detalhe_agendamento_cliente_final(
            db=db,
            token_sessao=token(db, "a@example.com"),
            tenant_slug="salao-a",
            agendamento_id=999999,
        )


def test_jwt_invalido_e_rejeitado(ambiente):
    db, reservas = ambiente

    with pytest.raises(SessaoVinculoInvalida):
        consultar(
            db, reservas,
            jwt="jwt-invalido",
        )


def test_conta_desativada_perde_acesso(ambiente):
    db, reservas = ambiente

    jwt = token(db, "a@example.com")
    conta = (
        db.query(ContaClienteFinal)
        .filter_by(email="a@example.com")
        .one()
    )
    conta.ativo = False
    db.commit()

    with pytest.raises(SessaoVinculoInvalida):
        consultar(
            db, reservas,
            jwt=jwt,
        )


def test_retorno_nao_expoe_dados_internos(ambiente):
    db, reservas = ambiente

    detalhe = consultar(db, reservas)

    assert set(detalhe) == {
        "id", "codigo_publico", "tenant_slug",
        "servico", "profissional", "data",
        "horario", "status", "valor",
    }
    assert "telefone_cliente" not in detalhe
    assert "observacao_interna" not in detalhe
    assert "conta_cliente_id" not in detalhe


def test_identificador_invalido_e_rejeitado(ambiente):
    db, _ = ambiente

    with pytest.raises(ValueError):
        obter_detalhe_agendamento_cliente_final(
            db=db,
            token_sessao=token(db, "a@example.com"),
            tenant_slug="salao-a",
            agendamento_id=0,
        )
