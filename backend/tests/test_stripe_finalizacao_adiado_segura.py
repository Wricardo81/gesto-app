import runpy
from pathlib import Path

import pytest
from fastapi import HTTPException


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_recuperacao_evento_fora_ordem.py"
)


def ferramentas():
    return runpy.run_path(str(BASE))


def test_adiado_nao_finaliza_antes_do_checkout():
    c = ferramentas()
    empresa, engine, db, criar, carregar, entregar = c["preparar"]()

    try:
        evento = c["evento_assinatura_nova"]()

        c["entregar_evento"](
            carregar, entregar, db, evento
        )

        with pytest.raises(HTTPException) as erro:
            c["entregar_evento"](
                carregar, entregar, db, evento
            )

        assert erro.value.status_code == 503
        assert c["consultar_registro"](db).status == "adiado"
        assert empresa.stripe_subscription_id == "sub_antiga"
        assert empresa.plano_ativo is False
    finally:
        db.close()
        engine.dispose()


def test_adiado_de_outra_assinatura_nao_finaliza():
    c = ferramentas()
    empresa, engine, db, criar, carregar, entregar = c["preparar"]()

    try:
        evento = c["evento_assinatura_nova"]()

        c["entregar_evento"](
            carregar, entregar, db, evento
        )

        # Simula que o checkout confirmou OUTRA assinatura.
        empresa.stripe_subscription_id = "sub_diferente"
        empresa.status_assinatura = "ativa"
        empresa.status_pagamento = "em_dia"
        empresa.plano_ativo = True

        with pytest.raises(HTTPException) as erro:
            c["entregar_evento"](
                carregar, entregar, db, evento
            )

        assert erro.value.status_code == 503
        assert c["consultar_registro"](db).status == "adiado"
        assert empresa.stripe_subscription_id == "sub_diferente"
    finally:
        db.close()
        engine.dispose()


def test_reentrega_autorizada_finaliza_sem_duplicar_financeiro():
    c = ferramentas()
    empresa, engine, db, criar, carregar, entregar = c["preparar"]()

    try:
        evento = c["evento_assinatura_nova"]()

        c["entregar_evento"](
            carregar, entregar, db, evento
        )

        c["completar_checkout"](
            criar, carregar, entregar, db
        )

        anterior = (
            empresa.stripe_subscription_id,
            empresa.status_pagamento,
            empresa.plano_ativo,
            empresa.assinatura_renova_em,
        )

        resposta = c["entregar_evento"](
            carregar, entregar, db, evento
        )

        registro = c["consultar_registro"](db)

        assert resposta.get("adiado") is not True
        assert registro.status == "processado"
        assert registro.processado_em is not None

        posterior = (
            empresa.stripe_subscription_id,
            empresa.status_pagamento,
            empresa.plano_ativo,
            empresa.assinatura_renova_em,
        )
        assert posterior == anterior
    finally:
        db.close()
        engine.dispose()
