from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from services import push_outbox_service


def criar_sessao():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    models.OutboxPush.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    return sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )


def criar_evento(
    db,
    *,
    chave="evento:1",
):
    return (
        push_outbox_service
        .criar_ou_obter_evento_outbox(
            db,
            barbearia_slug="tenant-a",
            chave_idempotencia=chave,
            evento="novo_agendamento",
            agendamento_id=1,
            payload=(
                '{"title":"Novo agendamento",'
                '"body":"Teste"}'
            ),
        )
    )


def test_cria_evento_push_pendente():
    Session = criar_sessao()
    db = Session()

    try:
        evento = criar_evento(
            db
        )

        assert evento.id is not None
        assert evento.status == "pendente"
        assert evento.tentativas == 0
        assert evento.ultimo_erro is None

    finally:
        db.close()


def test_mesma_chave_no_mesmo_tenant_e_idempotente():
    Session = criar_sessao()
    db = Session()

    try:
        primeiro = criar_evento(
            db,
            chave="evento:77",
        )

        segundo = (
            push_outbox_service
            .criar_ou_obter_evento_outbox(
                db,
                barbearia_slug="tenant-a",
                chave_idempotencia="evento:77",
                evento="cancelamento_agendamento",
                agendamento_id=77,
                payload='{"title":"Outro"}',
            )
        )

        assert primeiro.id == segundo.id

        assert (
            db.query(
                models.OutboxPush
            )
            .count()
            == 1
        )

    finally:
        db.close()


def test_mesma_chave_em_tenants_diferentes_e_permitida():
    Session = criar_sessao()
    db = Session()

    try:
        primeiro = criar_evento(
            db,
            chave="evento:88",
        )

        segundo = (
            push_outbox_service
            .criar_ou_obter_evento_outbox(
                db,
                barbearia_slug="tenant-b",
                chave_idempotencia="evento:88",
                evento="confirmacao_presenca",
                agendamento_id=88,
                payload='{"title":"Confirmado"}',
            )
        )

        assert primeiro.id != segundo.id

    finally:
        db.close()


def test_claim_marca_evento_como_processando():
    Session = criar_sessao()
    db = Session()

    try:
        evento = criar_evento(
            db
        )

        eventos = (
            push_outbox_service
            .claim_eventos_outbox(
                db,
                limite=10,
            )
        )

        assert len(eventos) == 1
        assert eventos[0].id == evento.id
        assert eventos[0].status == "processando"
        assert (
            eventos[0].processando_desde
            is not None
        )

    finally:
        db.close()


def test_processador_marca_evento_enviado():
    Session = criar_sessao()
    db = Session()

    chamadas = []

    try:
        evento = criar_evento(
            db
        )

        def entregador(
            evento_outbox,
            payload,
        ):
            chamadas.append(
                (
                    evento_outbox.id,
                    payload["title"],
                )
            )

        resultado = (
            push_outbox_service
            .processar_lote_outbox(
                db,
                entregador=entregador,
            )
        )

        db.refresh(
            evento
        )

        assert resultado["selecionadas"] == 1
        assert resultado["enviadas"] == 1
        assert resultado["falhas"] == 0

        assert chamadas == [
            (
                evento.id,
                "Novo agendamento",
            )
        ]

        assert evento.status == "enviada"
        assert evento.tentativas == 1
        assert evento.enviado_em is not None

    finally:
        db.close()


def test_falha_agenda_retry_com_backoff():
    Session = criar_sessao()
    db = Session()

    try:
        evento = criar_evento(
            db
        )

        def entregador(
            evento_outbox,
            payload,
        ):
            raise RuntimeError(
                "provedor indisponivel"
            )

        resultado = (
            push_outbox_service
            .processar_lote_outbox(
                db,
                entregador=entregador,
            )
        )

        db.refresh(
            evento
        )

        assert resultado["selecionadas"] == 1
        assert resultado["enviadas"] == 0
        assert resultado["falhas"] == 1

        assert evento.status == "erro"
        assert evento.tentativas == 1
        assert (
            evento.ultimo_erro
            == "provedor indisponivel"
        )

        assert (
            evento.proxima_tentativa_em
            is not None
        )

        assert (
            push_outbox_service
            .listar_eventos_recuperaveis(
                db
            )
            == []
        )

    finally:
        db.close()


def test_claim_abandonado_e_recuperado():
    Session = criar_sessao()
    db = Session()

    try:
        evento = criar_evento(
            db
        )

        evento.status = "processando"

        evento.processando_desde = (
            push_outbox_service
            .agora_utc_naive()
            - timedelta(
                seconds=(
                    push_outbox_service
                    .CLAIM_EXPIRA_SEGUNDOS
                    + 10
                )
            )
        )

        db.commit()

        eventos = (
            push_outbox_service
            .claim_eventos_outbox(
                db
            )
        )

        assert len(eventos) == 1
        assert eventos[0].id == evento.id
        assert eventos[0].status == "processando"

    finally:
        db.close()


def test_quinta_falha_esgota_evento():
    Session = criar_sessao()
    db = Session()

    try:
        evento = criar_evento(
            db
        )

        evento.status = "processando"
        evento.tentativas = 4

        db.commit()

        def entregador(
            evento_outbox,
            payload,
        ):
            raise RuntimeError(
                "falha definitiva"
            )

        try:
            (
                push_outbox_service
                .tentar_entregar_evento_outbox(
                    db,
                    evento=evento,
                    entregador=entregador,
                )
            )
        except RuntimeError:
            pass

        db.refresh(
            evento
        )

        assert evento.tentativas == 5
        assert evento.status == "esgotada"
        assert evento.proxima_tentativa_em is None

    finally:
        db.close()
