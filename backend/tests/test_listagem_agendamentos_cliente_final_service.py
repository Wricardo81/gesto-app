"""Listagem segura de reservas por conta autenticada."""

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
from services.listagem_agendamentos_cliente_final_service import (
    listar_agendamentos_cliente_final,
)


SENHA = "SenhaSegura2026!"


@pytest.fixture
def db():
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
        with Session(engine) as sessao:
            momento = datetime.now(timezone.utc).replace(
                tzinfo=None
            )

            contas = {}

            for email in (
                "cliente-a@example.com",
                "cliente-b@example.com",
                "cliente-sem-reservas@example.com",
            ):
                conta = ContaClienteFinal(
                    nome="Cliente Teste",
                    email=email,
                    senha_hash=gerar_hash_senha(SENHA),
                    email_confirmado_em=momento,
                    ativo=True,
                    criado_em=momento,
                    atualizado_em=momento,
                )

                sessao.add(conta)
                sessao.flush()
                contas[email] = conta.id

            reservas = [
                ("salao-a", "RESERVA-A1", 10),
                ("barbearia-b", "RESERVA-A2", 11),
                ("salao-a", "RESERVA-B1", 12),
                ("salao-a", "RESERVA-SEM-VINCULO", 13),
            ]

            ids = {}

            for tenant, codigo, dia in reservas:
                reserva = Agendamento(
                    barbearia_slug=tenant,
                    codigo_publico=codigo,
                    cliente_nome="Nome igual para todos",
                    telefone_cliente="81999999999",
                    servico="Corte",
                    data=date(2026, 12, dia),
                    horario="14:00",
                    status="confirmado",
                )

                sessao.add(reserva)
                sessao.flush()
                ids[codigo] = reserva.id

            for email, codigo in (
                ("cliente-a@example.com", "RESERVA-A1"),
                ("cliente-a@example.com", "RESERVA-A2"),
                ("cliente-b@example.com", "RESERVA-B1"),
            ):
                sessao.add(
                    VinculoContaAgendamento(
                        conta_cliente_id=contas[email],
                        agendamento_id=ids[codigo],
                        origem_comprovacao="credencial_individual",
                        vinculado_em=momento,
                    )
                )

            sessao.commit()
            yield sessao
    finally:
        engine.dispose()


def jwt(db, email):
    return autenticar_cliente_final(
        db=db,
        email=email,
        senha=SENHA,
    )["access_token"]


def listar(db, email, tenant=None):
    return listar_agendamentos_cliente_final(
        db=db,
        token_sessao=jwt(db, email),
        tenant_slug=tenant,
    )


def codigos(reservas):
    return {reserva["codigo_publico"] for reserva in reservas}


def test_cliente_a_visualiza_suas_duas_reservas(db):
    reservas = listar(db, "cliente-a@example.com")

    assert codigos(reservas) == {
        "RESERVA-A1",
        "RESERVA-A2",
    }


def test_cliente_b_nao_visualiza_reservas_de_a(db):
    reservas = listar(db, "cliente-b@example.com")

    assert codigos(reservas) == {"RESERVA-B1"}


def test_mesmo_telefone_nao_concede_acesso(db):
    reservas = listar(db, "cliente-a@example.com")

    assert "RESERVA-B1" not in codigos(reservas)
    assert "RESERVA-SEM-VINCULO" not in codigos(reservas)


def test_filtro_por_tenant(db):
    reservas = listar(
        db,
        "cliente-a@example.com",
        tenant="salao-a",
    )

    assert codigos(reservas) == {"RESERVA-A1"}
    assert all(
        reserva["tenant_slug"] == "salao-a"
        for reserva in reservas
    )


def test_tenant_sem_reservas_retorna_lista_vazia(db):
    reservas = listar(
        db,
        "cliente-a@example.com",
        tenant="outro-estabelecimento",
    )

    assert reservas == []


def test_conta_sem_vinculos_retorna_lista_vazia(db):
    reservas = listar(
        db,
        "cliente-sem-reservas@example.com",
    )

    assert reservas == []


def test_jwt_invalido_e_rejeitado(db):
    with pytest.raises(SessaoVinculoInvalida):
        listar_agendamentos_cliente_final(
            db=db,
            token_sessao="jwt-invalido",
        )


def test_jwt_ausente_e_rejeitado(db):
    with pytest.raises(SessaoVinculoInvalida):
        listar_agendamentos_cliente_final(
            db=db,
            token_sessao="",
        )


def test_resposta_nao_expoe_campos_internos(db):
    reservas = listar(db, "cliente-a@example.com")

    for reserva in reservas:
        assert "telefone_cliente" not in reserva
        assert "senha_hash" not in reserva
        assert "observacao_interna" not in reserva
        assert "conta_cliente_id" not in reserva


def test_filtro_vazio_e_rejeitado(db):
    with pytest.raises(ValueError):
        listar(
            db,
            "cliente-a@example.com",
            tenant="",
        )
