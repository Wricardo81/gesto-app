import ast
import runpy
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import models


PASTA = Path(__file__).resolve().parent
ROUTER = PASTA.parent / "routers" / "assinatura_stripe_router.py"


def ferramentas():
    simulador = runpy.run_path(
        str(PASTA / "test_stripe_checkout_atrasado_comportamental.py")
    )
    idempotencia = runpy.run_path(
        str(PASTA / "test_stripe_webhook_idempotencia_comportamental.py")
    )

    return simulador, idempotencia


def processador_real_assinatura():
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "atualizar_barbearia_por_assinatura"
    ]

    assert len(funcoes) == 1
    funcoes[0].decorator_list = []

    ambiente = {
        "Session": Session,
        "models": models,
        # Adaptador exclusivo do simulador em memoria.
        # Os testes do helper real verificam FOR UPDATE.
        "bloquear_barbearia_stripe": (
            lambda db, barbearia_id: (
                db.query(models.Barbearia)
                .filter(
                    models.Barbearia.id == int(barbearia_id)
                )
                .first()
            )
        ),
        "datetime": datetime,
        "capturar_estado_assinatura": lambda empresa: {},
        "registrar_evento_ciclo_vida_assinatura":
            lambda *args, **kwargs: None,
        "obter_plano_assinatura": lambda codigo: None,
        "timestamp_para_datetime":
            lambda valor: (
                datetime.fromtimestamp(
                    valor, UTC
                ).replace(tzinfo=None)
                if valor is not None else None
            ),
    }

    modulo = ast.fix_missing_locations(
        ast.Module(body=funcoes, type_ignores=[])
    )

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return ambiente["atualizar_barbearia_por_assinatura"]


def evento_assinatura_nova():
    return {
        "id": "evt_nova_assinatura_antes_checkout",
        "type": "customer.subscription.created",
        "created": 1789999000,
        "data": {
            "object": {
                "id": "sub_nova",
                "customer": "cus_teste",
                "metadata": {"barbearia_id": "1"},
                "status": "active",
                "current_period_start": 1790000000,
                "current_period_end": 1791000000,
            }
        },
    }


def preparar():
    simulador, idempotencia = ferramentas()

    empresa = simulador["empresa"](
        "checkout_criado",
        "pendente",
        False,
        "sub_antiga",
    )

    empresa.stripe_checkout_session_id = "cs_teste"
    empresa.assinatura_renova_em = None

    engine = create_engine("sqlite+pysqlite:///:memory:")
    models.EventoStripeRecebido.__table__.create(bind=engine)

    db = simulador["SessaoTeste"](engine, empresa)

    return (
        empresa,
        engine,
        db,
        simulador["checkout"],
        idempotencia["carregar_webhook"],
        idempotencia["entregar"],
    )


def entregar_evento(carregar, entregar, db, evento):
    webhook = carregar(
        evento,
        processador_real_assinatura(),
    )

    # A consulta retorna o estado atual do Stripe,
    # nao reaplica o snapshot do evento antigo.
    def consultar_assinatura(
        *, subscription_id, barbearia_id, customer_id
    ):
        assert subscription_id == "sub_nova"
        assert str(barbearia_id) == "1"
        assert customer_id == "cus_teste"

        return {
            "id": "sub_nova",
            "metadata": {"barbearia_id": "1"},
            "customer": "cus_teste",
            "status": "active",
            "current_period_end": 1791000000,
        }

    webhook.__globals__[
        "obter_assinatura_stripe_validada"
    ] = consultar_assinatura

    return entregar(webhook, db)


def completar_checkout(criar_checkout, carregar, entregar, db):
    evento = criar_checkout(
        "evt_checkout_confirmacao_nova",
        "sub_nova",
        "paid",
    )
    return entregar_evento(
        carregar, entregar, db, evento
    )


def consultar_registro(db):
    return db.query(
        models.EventoStripeRecebido
    ).filter_by(
        stripe_event_id="evt_nova_assinatura_antes_checkout"
    ).one()


def test_evento_antecipado_nao_substitui_assinatura_antiga():
    empresa, engine, db, criar, carregar, entregar = preparar()

    try:
        entregar_evento(
            carregar,
            entregar,
            db,
            evento_assinatura_nova(),
        )

        assert empresa.stripe_subscription_id == "sub_antiga"
        assert empresa.status_assinatura == "checkout_criado"
        assert empresa.plano_ativo is False

        # Evento ainda nao aplicado: permanece recuperavel.
        registro = consultar_registro(db)
        assert registro.status == "adiado"
        assert registro.processado_em is None
    finally:
        db.close()
        engine.dispose()


def test_checkout_recupera_dados_do_evento_antecipado():
    empresa, engine, db, criar, carregar, entregar = preparar()

    try:
        entregar_evento(
            carregar,
            entregar,
            db,
            evento_assinatura_nova(),
        )

        completar_checkout(criar, carregar, entregar, db)

        assert empresa.stripe_subscription_id == "sub_nova"
        assert empresa.status_pagamento == "em_dia"
        assert empresa.plano_ativo is True

        # O evento de subscription continha a renovacao.
        # Esperamos sincronizacao apos o checkout.
        assert empresa.assinatura_renova_em == (
            datetime.fromtimestamp(
                1791000000, UTC
            ).replace(tzinfo=None)
        )
    finally:
        db.close()
        engine.dispose()


def test_reentrega_recupera_assinatura_apos_checkout():
    empresa, engine, db, criar, carregar, entregar = preparar()

    try:
        evento = evento_assinatura_nova()

        entregar_evento(carregar, entregar, db, evento)
        completar_checkout(criar, carregar, entregar, db)

        resposta = entregar_evento(
            carregar,
            entregar,
            db,
            evento,
        )

        assert empresa.stripe_subscription_id == "sub_nova"

        # A reentrega precisa resultar em sincronizacao;
        # retornar apenas duplicado nao basta.
        assert empresa.assinatura_renova_em == (
            datetime.fromtimestamp(
                1791000000, UTC
            ).replace(tzinfo=None)
        ), f"Evento nao recuperado: {resposta}"
    finally:
        db.close()
        engine.dispose()
