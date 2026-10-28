import runpy
from pathlib import Path

import pytest
import models


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_recuperacao_evento_fora_ordem.py"
)


def ferramentas():
    return runpy.run_path(str(BASE))


def preparar_evento_adiado_e_checkout():
    c = ferramentas()

    empresa, engine, db, criar, carregar, entregar = (
        c["preparar"]()
    )

    evento = c["evento_assinatura_nova"]()

    c["entregar_evento"](
        carregar, entregar, db, evento
    )

    assert c["consultar_registro"](db).status == "adiado"

    c["completar_checkout"](
        criar, carregar, entregar, db
    )

    assert empresa.stripe_subscription_id == "sub_nova"

    return c, empresa, engine, db, carregar, entregar, evento


def estado_financeiro(empresa):
    return (
        empresa.stripe_subscription_id,
        empresa.status_assinatura,
        empresa.status_pagamento,
        empresa.plano_ativo,
        empresa.assinatura_renova_em,
    )


def reentregar_com_erro(c, carregar, entregar, db, evento, erro):
    webhook = carregar(
        evento,
        c["processador_real_assinatura"](),
    )

    def consulta_com_falha(**kwargs):
        raise erro

    webhook.__globals__[
        "obter_assinatura_stripe_validada"
    ] = consulta_com_falha

    return entregar(webhook, db)


def test_indisponibilidade_preserva_evento_adiado():
    c, empresa, engine, db, carregar, entregar, evento = (
        preparar_evento_adiado_e_checkout()
    )

    try:
        anterior = estado_financeiro(empresa)

        with pytest.raises(
            RuntimeError,
            match="Stripe indisponivel",
        ):
            reentregar_com_erro(
                c, carregar, entregar, db, evento,
                RuntimeError("Stripe indisponivel"),
            )

        registro = c["consultar_registro"](db)

        assert registro.status == "adiado"
        assert registro.processado_em is None
        assert estado_financeiro(empresa) == anterior
    finally:
        db.close()
        engine.dispose()


def test_identidade_invalida_bloqueia_finalizacao():
    c, empresa, engine, db, carregar, entregar, evento = (
        preparar_evento_adiado_e_checkout()
    )

    try:
        anterior = estado_financeiro(empresa)

        with pytest.raises(
            ValueError,
            match="outra empresa",
        ):
            reentregar_com_erro(
                c, carregar, entregar, db, evento,
                ValueError("Assinatura pertence a outra empresa"),
            )

        registro = c["consultar_registro"](db)

        assert registro.status == "adiado"
        assert registro.processado_em is None
        assert estado_financeiro(empresa) == anterior
    finally:
        db.close()
        engine.dispose()


def test_nova_tentativa_conclui_sem_refazer_financeiro():
    c, empresa, engine, db, carregar, entregar, evento = (
        preparar_evento_adiado_e_checkout()
    )

    try:
        anterior = estado_financeiro(empresa)

        with pytest.raises(RuntimeError):
            reentregar_com_erro(
                c, carregar, entregar, db, evento,
                RuntimeError("Falha temporaria"),
            )

        assert c["consultar_registro"](db).status == "adiado"

        resposta = c["entregar_evento"](
            carregar, entregar, db, evento
        )

        registro = c["consultar_registro"](db)

        assert resposta.get("recuperado") is True
        assert registro.status == "processado"
        assert registro.processado_em is not None
        assert estado_financeiro(empresa) == anterior

        registros = db.query(
            models.EventoStripeRecebido
        ).filter_by(
            stripe_event_id=evento["id"]
        ).all()

        assert len(registros) == 1
    finally:
        db.close()
        engine.dispose()
