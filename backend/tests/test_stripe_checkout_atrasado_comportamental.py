import runpy
from pathlib import Path
from types import SimpleNamespace

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import models


BASE_TESTE = (
    Path(__file__).resolve().parent
    / "test_stripe_webhook_idempotencia_comportamental.py"
)


def carregar_simulador():
    contexto = runpy.run_path(str(BASE_TESTE))

    return (
        contexto["carregar_webhook"],
        contexto["entregar"],
    )


class ConsultaEmpresa:
    def __init__(self, empresa):
        self.empresa = empresa

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.empresa


class SessaoTeste(Session):
    def __init__(self, engine, empresa):
        super().__init__(bind=engine)
        self.empresa_teste = empresa

    def query(self, *entities, **kwargs):
        if (
            len(entities) == 1
            and entities[0] is models.Barbearia
        ):
            return ConsultaEmpresa(self.empresa_teste)

        return super().query(*entities, **kwargs)


def empresa(
    status_assinatura,
    status_pagamento,
    plano_ativo,
    subscription_id,
):
    return SimpleNamespace(
        id=1,
        status_assinatura=status_assinatura,
        status_pagamento=status_pagamento,
        plano_ativo=plano_ativo,
        stripe_subscription_id=subscription_id,
        stripe_customer_id="cus_teste",
    )


def checkout(
    event_id,
    subscription_id,
    payment_status,
):
    return {
        "id": event_id,
        "type": "checkout.session.completed",
        "created": 1790000000,
        "data": {
            "object": {
                "id": "cs_teste",
                "metadata": {"barbearia_id": "1"},
                "subscription": subscription_id,
                "customer": "cus_teste",
                "payment_status": payment_status,
            }
        },
    }


def executar_checkout(empresa_teste, evento):
    carregar_webhook, entregar = carregar_simulador()

    webhook = carregar_webhook(
        evento,
        lambda *args, **kwargs: None,
    )

    engine = create_engine("sqlite+pysqlite:///:memory:")

    try:
        models.EventoStripeRecebido.__table__.create(
            bind=engine
        )

        with SessaoTeste(engine, empresa_teste) as db:
            entregar(webhook, db)

        with Session(engine) as db:
            registros = db.query(
                models.EventoStripeRecebido
            ).all()

            assert len(registros) == 1
            assert registros[0].status in {
                "processado", "ignorado"
            }
    finally:
        engine.dispose()


def test_checkout_pendente_nao_rebaixa_assinatura_ativa():
    atual = empresa(
        "active", "em_dia", True, "sub_ativa"
    )

    executar_checkout(
        atual,
        checkout(
            "evt_checkout_antigo_pendente",
            "sub_ativa",
            "unpaid",
        ),
    )

    assert atual.status_assinatura == "active"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True


def test_checkout_pago_nao_reativa_assinatura_cancelada():
    atual = empresa(
        "canceled", "cancelado", False, "sub_cancelada"
    )

    executar_checkout(
        atual,
        checkout(
            "evt_checkout_antigo_pago",
            "sub_cancelada",
            "paid",
        ),
    )

    assert atual.status_assinatura == "canceled"
    assert atual.status_pagamento == "cancelado"
    assert atual.plano_ativo is False


def test_checkout_pago_de_trial_preserva_fluxo_normal():
    atual = empresa(
        "trial", "trial", False, None
    )

    executar_checkout(
        atual,
        checkout(
            "evt_checkout_novo_pago",
            "sub_nova",
            "paid",
        ),
    )

    assert atual.status_assinatura == "ativa"
    assert atual.status_pagamento == "em_dia"
    assert atual.plano_ativo is True
    assert atual.stripe_subscription_id == "sub_nova"
