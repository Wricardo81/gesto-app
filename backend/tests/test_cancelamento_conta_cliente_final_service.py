"""Cancelamento autenticado com SQLite e outbox simulada."""

from datetime import date, datetime, timezone
from unittest.mock import Mock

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
from services.cancelamento_conta_cliente_final_service import (
    CancelamentoClienteNaoEncontrado,
    CancelamentoClienteNaoPermitido,
    cancelar_agendamento_conta_cliente_final,
)


SENHA = "SenhaSegura2026!"


@pytest.fixture
def ambiente(monkeypatch):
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

    from routers import agendamento_router
    from services import (
        push_notification_service,
        push_outbox_service,
    )

    # Os testes exercitam o cancelamento real, sem enviar
    # notificacoes ou depender de tabelas de outbox.
    monkeypatch.setattr(
        agendamento_router,
        "obter_configuracao_cancelamento",
        lambda db, tenant: 3,
    )

    outbox = Mock(return_value=None)

    monkeypatch.setattr(
        push_outbox_service,
        "criar_ou_obter_evento_outbox",
        outbox,
    )

    monkeypatch.setattr(
        push_notification_service,
        "montar_payload_cancelamento_agendamento_admin",
        lambda reserva: "payload-ficticio",
    )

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

            for tenant, codigo, dia, status in (
                ("salao-a", "RESERVA-A", 10, "confirmado"),
                ("barbearia-b", "RESERVA-B", 11, "confirmado"),
                ("salao-a", "SEM-VINCULO", 12, "confirmado"),
                ("salao-a", "CONCLUIDO", 13, "concluido"),
                ("salao-a", "PASSADO", 1, "confirmado"),
            ):
                ano = 2025 if codigo == "PASSADO" else 2027

                reserva = Agendamento(
                    barbearia_slug=tenant,
                    codigo_publico=codigo,
                    cliente_nome="Mesmo Nome",
                    telefone_cliente="81999999999",
                    servico="Corte",
                    data=date(ano, 12, dia),
                    horario="14:00",
                    status=status,
                )
                db.add(reserva)
                db.flush()
                reservas[codigo] = reserva.id

            for email, codigo in (
                ("a@example.com", "RESERVA-A"),
                ("b@example.com", "RESERVA-B"),
                ("a@example.com", "CONCLUIDO"),
                ("a@example.com", "PASSADO"),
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
            yield db, reservas, outbox
    finally:
        engine.dispose()


def jwt(db, email="a@example.com"):
    return autenticar_cliente_final(
        db=db,
        email=email,
        senha=SENHA,
    )["access_token"]


def cancelar(
    db,
    reservas,
    *,
    email="a@example.com",
    tenant="salao-a",
    codigo="RESERVA-A",
    token=None,
    motivo=None,
):
    return cancelar_agendamento_conta_cliente_final(
        db=db,
        token_sessao=token if token is not None else jwt(db, email),
        tenant_slug=tenant,
        agendamento_id=reservas[codigo],
        motivo_cancelamento=motivo,
    )


def status_reserva(db, reserva_id):
    db.expire_all()
    return db.get(Agendamento, reserva_id).status


def test_cancelamento_valido_atualiza_reserva(ambiente):
    db, reservas, outbox = ambiente

    resultado = cancelar(
        db,
        reservas,
        motivo="Compromisso pessoal",
    )

    assert resultado["status"] == "cancelado"
    assert status_reserva(db, reservas["RESERVA-A"]) == "cancelado"

    reserva = db.get(Agendamento, reservas["RESERVA-A"])
    assert reserva.motivo_cancelamento == "Compromisso pessoal"
    assert reserva.cancelado_por == "cliente"
    assert reserva.cancelado_em is not None

    outbox.assert_called_once()
    assert outbox.call_args.kwargs["commit"] is False
    assert outbox.call_args.kwargs["chave_idempotencia"] == (
        f"cancelamento-agendamento:{reserva.id}"
    )


def test_outra_conta_nao_cancela_reserva(ambiente):
    db, reservas, outbox = ambiente

    with pytest.raises(CancelamentoClienteNaoEncontrado):
        cancelar(db, reservas, email="b@example.com")

    assert status_reserva(db, reservas["RESERVA-A"]) == "confirmado"
    outbox.assert_not_called()


def test_tenant_errado_nao_cancela(ambiente):
    db, reservas, outbox = ambiente

    with pytest.raises(CancelamentoClienteNaoEncontrado):
        cancelar(db, reservas, tenant="barbearia-b")

    assert status_reserva(db, reservas["RESERVA-A"]) == "confirmado"
    outbox.assert_not_called()


def test_reserva_sem_vinculo_nao_pode_ser_cancelada(ambiente):
    db, reservas, outbox = ambiente

    with pytest.raises(CancelamentoClienteNaoEncontrado):
        cancelar(db, reservas, codigo="SEM-VINCULO")

    assert status_reserva(db, reservas["SEM-VINCULO"]) == "confirmado"
    outbox.assert_not_called()


def test_sessao_invalida_rejeitada(ambiente):
    db, reservas, outbox = ambiente

    with pytest.raises(SessaoVinculoInvalida):
        cancelar(db, reservas, token="jwt-invalido")

    assert status_reserva(db, reservas["RESERVA-A"]) == "confirmado"
    outbox.assert_not_called()


def test_reserva_concluida_nao_pode_ser_cancelada(ambiente):
    db, reservas, outbox = ambiente

    with pytest.raises(CancelamentoClienteNaoPermitido):
        cancelar(db, reservas, codigo="CONCLUIDO")

    assert status_reserva(db, reservas["CONCLUIDO"]) == "concluido"
    outbox.assert_not_called()


def test_reserva_passada_nao_pode_ser_cancelada(ambiente):
    db, reservas, outbox = ambiente

    with pytest.raises(CancelamentoClienteNaoPermitido):
        cancelar(db, reservas, codigo="PASSADO")

    assert status_reserva(db, reservas["PASSADO"]) == "confirmado"
    outbox.assert_not_called()


def test_cancelamento_repetido_nao_gera_nova_outbox(ambiente):
    db, reservas, outbox = ambiente

    cancelar(db, reservas)

    with pytest.raises(CancelamentoClienteNaoPermitido):
        cancelar(db, reservas)

    assert outbox.call_count == 1


def test_erro_na_outbox_desfaz_cancelamento(
    ambiente,
):
    db, reservas, outbox = ambiente
    outbox.side_effect = RuntimeError("Falha simulada")

    with pytest.raises(RuntimeError, match="Falha simulada"):
        cancelar(db, reservas)

    assert status_reserva(db, reservas["RESERVA-A"]) == "confirmado"


def test_conta_desativada_nao_cancela(ambiente):
    db, reservas, outbox = ambiente

    token = jwt(db)
    conta = (
        db.query(ContaClienteFinal)
        .filter_by(email="a@example.com")
        .one()
    )
    conta.ativo = False
    db.commit()

    with pytest.raises(SessaoVinculoInvalida):
        cancelar(db, reservas, token=token)

    assert status_reserva(db, reservas["RESERVA-A"]) == "confirmado"
    outbox.assert_not_called()


def test_motivo_extenso_rejeitado(ambiente):
    db, reservas, outbox = ambiente

    with pytest.raises(ValueError):
        cancelar(db, reservas, motivo="X" * 501)

    assert status_reserva(db, reservas["RESERVA-A"]) == "confirmado"
    outbox.assert_not_called()
