import ast
import asyncio
from datetime import datetime, UTC
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    insert,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


class RequisicaoSimulada:
    async def body(self):
        return b"evento-de-teste"


def carregar_webhook(evento, processador):
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.AsyncFunctionDef)
        and no.name == "webhook_stripe"
    ]

    assert len(funcoes) == 1

    # O decorador FastAPI depende do router original.
    # Removemos apenas na funcao extraida para o teste.
    funcoes[0].decorator_list = []

    erro_assinatura = type(
        "SignatureVerificationError",
        (Exception,),
        {},
    )

    stripe_simulado = SimpleNamespace(
        Webhook=SimpleNamespace(
            construct_event=lambda **kwargs: evento,
        ),
        error=SimpleNamespace(
            SignatureVerificationError=erro_assinatura,
        ),
    )

    ambiente = {
        "Request": object,
        "Session": Session,
        "Header": lambda **kwargs: None,
        "Depends": lambda dependencia: None,
        "get_db": lambda: None,
        "HTTPException": HTTPException,
        "IntegrityError": IntegrityError,
        "stripe": stripe_simulado,
        "settings": SimpleNamespace(
            stripe_webhook_secret="segredo-simulado",
        ),
        "models": models,
        # Adaptador exclusivo dos testes com banco simulado.
        # O helper real e seu FOR UPDATE sao testados
        # separadamente, sem substituir codigo de producao.
        "bloquear_barbearia_stripe": (
            lambda db, barbearia_id: (
                db.query(models.Barbearia)
                .filter(
                    models.Barbearia.id == int(barbearia_id)
                )
                .first()
            )
        ),
        # Somente para testes que nao precisam exercitar a
        # API Stripe. Testes de reconciliacao substituem
        # explicitamente esta funcao no ambiente do webhook.
        "obter_assinatura_stripe_validada": (
            lambda *, subscription_id, barbearia_id, customer_id: {
                "id": subscription_id,
                "metadata": {
                    "barbearia_id": str(barbearia_id),
                },
                "customer": customer_id,
                "status": "active",
            }
        ),
        "datetime": datetime,
        "UTC": UTC,
        "atualizar_barbearia_por_assinatura": processador,
        "atualizar_barbearia_por_invoice": processador,
        "registrar_evento_ciclo_vida_assinatura":
            lambda *args, **kwargs: None,
        "capturar_estado_assinatura":
            lambda empresa: {},
    }

    modulo = ast.fix_missing_locations(
        ast.Module(body=funcoes, type_ignores=[])
    )

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return ambiente["webhook_stripe"]


@pytest.fixture
def banco():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    metadata = MetaData()

    efeitos = Table(
        "efeitos_financeiros_simulados",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("tipo_evento", String(120), nullable=False),
    )

    metadata.create_all(engine)

    models.EventoStripeRecebido.__table__.create(
        bind=engine
    )

    try:
        yield engine, efeitos
    finally:
        engine.dispose()


def evento_stripe(identificador="evt_teste_001"):
    evento = {
        "type": "customer.subscription.updated",
        "created": 1790000000,
        "data": {
            "object": {
                "id": "sub_teste_001",
                "status": "active",
                "metadata": {"barbearia_id": "1"},
            }
        },
    }

    if identificador is not None:
        evento["id"] = identificador

    return evento


def processador_simulado(efeitos, falhar=False):
    def processar(db, objeto, **kwargs):
        db.execute(
            insert(efeitos).values(
                tipo_evento="subscription.updated",
            )
        )

        if falhar:
            raise RuntimeError("Falha financeira simulada")

    return processar


def entregar(webhook, db):
    return asyncio.run(
        webhook(
            RequisicaoSimulada(),
            stripe_signature="assinatura-simulada",
            db=db,
        )
    )


def contar(db, tabela):
    return len(db.execute(select(tabela)).all())


def test_evento_novo_registra_efeito_e_processamento(banco):
    engine, efeitos = banco
    evento = evento_stripe("evt_novo")
    webhook = carregar_webhook(
        evento,
        processador_simulado(efeitos),
    )

    with Session(engine) as db:
        entregar(webhook, db)

    with Session(engine) as db:
        assert contar(db, efeitos) == 1

        registros = db.query(
            models.EventoStripeRecebido
        ).all()

        assert len(registros) == 1
        assert registros[0].stripe_event_id == "evt_novo"
        assert registros[0].status == "processado"
        assert registros[0].processado_em is not None


def test_mesmo_evento_entregue_duas_vezes_nao_repete_efeito(banco):
    engine, efeitos = banco
    evento = evento_stripe("evt_duplicado")
    webhook = carregar_webhook(
        evento,
        processador_simulado(efeitos),
    )

    with Session(engine) as db:
        entregar(webhook, db)

    with Session(engine) as db:
        entregar(webhook, db)

    with Session(engine) as db:
        assert contar(db, efeitos) == 1

        assert db.query(
            models.EventoStripeRecebido
        ).count() == 1


def test_evento_sem_id_nao_processa_financeiro(banco):
    engine, efeitos = banco
    evento = evento_stripe(None)
    webhook = carregar_webhook(
        evento,
        processador_simulado(efeitos),
    )

    with Session(engine) as db:
        with pytest.raises(HTTPException) as erro:
            entregar(webhook, db)

        assert erro.value.status_code == 400

    with Session(engine) as db:
        assert contar(db, efeitos) == 0

        assert db.query(
            models.EventoStripeRecebido
        ).count() == 0


def test_falha_reverte_efeito_e_permite_reentrega(banco):
    engine, efeitos = banco
    evento = evento_stripe("evt_retentativa")

    webhook_com_falha = carregar_webhook(
        evento,
        processador_simulado(efeitos, falhar=True),
    )

    with Session(engine) as db:
        with pytest.raises(
            RuntimeError,
            match="Falha financeira simulada",
        ):
            entregar(webhook_com_falha, db)

        assert not db.in_transaction(), (
            "Webhook precisa executar rollback "
            "quando o processamento falha."
        )

    with Session(engine) as db:
        assert contar(db, efeitos) == 0

        assert db.query(
            models.EventoStripeRecebido
        ).count() == 0

    webhook_recuperado = carregar_webhook(
        evento,
        processador_simulado(efeitos),
    )

    with Session(engine) as db:
        entregar(webhook_recuperado, db)

    with Session(engine) as db:
        assert contar(db, efeitos) == 1
        assert db.query(
            models.EventoStripeRecebido
        ).count() == 1
