import runpy
from pathlib import Path

from fastapi import HTTPException


PASTA = Path(__file__).resolve().parent


def test_recontratacao_durante_consulta_nao_finaliza_evento_antigo():
    ferramentas = runpy.run_path(
        str(
            PASTA
            / "test_stripe_recuperacao_evento_fora_ordem.py"
        )
    )

    (
        empresa,
        engine,
        db,
        criar,
        carregar,
        entregar,
    ) = ferramentas["preparar"]()

    try:
        evento = ferramentas["evento_assinatura_nova"]()

        # Primeira entrega: assinatura chega antes do checkout.
        ferramentas["entregar_evento"](
            carregar, entregar, db, evento
        )

        # Checkout conclui e autoriza a assinatura nova.
        ferramentas["completar_checkout"](
            criar, carregar, entregar, db
        )

        assert empresa.stripe_subscription_id == "sub_nova"

        registro = ferramentas["consultar_registro"](db)
        assert registro.status == "adiado"

        webhook = carregar(
            evento,
            ferramentas["processador_real_assinatura"](),
        )

        ordem = []

        def consultar_stripe(
            *, subscription_id, barbearia_id, customer_id
        ):
            ordem.append("stripe")

            assert subscription_id == "sub_nova"
            assert str(barbearia_id) == "1"
            assert customer_id == "cus_teste"

            # Simula outra contratacao concluida enquanto
            # a resposta externa ainda esta em andamento.
            empresa.stripe_subscription_id = "sub_substituta"
            empresa.stripe_customer_id = "cus_substituto"
            empresa.stripe_checkout_session_id = (
                "cs_substituta"
            )

            return {
                "id": "sub_nova",
                "metadata": {"barbearia_id": "1"},
                "customer": "cus_teste",
                "status": "active",
            }

        def bloquear_empresa(sessao, empresa_id):
            ordem.append("bloqueio")
            assert sessao is db
            assert str(empresa_id) == "1"
            return empresa

        webhook.__globals__[
            "obter_assinatura_stripe_validada"
        ] = consultar_stripe

        webhook.__globals__[
            "bloquear_barbearia_stripe"
        ] = bloquear_empresa

        erro = None
        resposta = None

        try:
            resposta = entregar(webhook, db)
        except HTTPException as exc:
            erro = exc

        # A chamada externa nao pode ocorrer
        # enquanto o bloqueio esta adquirido.
        assert ordem == ["stripe", "bloqueio"], (
            "Ordem insegura da validacao Stripe "
            f"e bloqueio da empresa: {ordem}"
        )

        assert erro is not None, (
            "Evento antigo foi aceito apos recontratacao: "
            f"{resposta}"
        )

        assert erro.status_code == 503

        db.expire_all()

        registro = ferramentas["consultar_registro"](db)

        assert registro.status == "adiado"
        assert registro.processado_em is None

        assert empresa.stripe_subscription_id == (
            "sub_substituta"
        )
        assert empresa.stripe_customer_id == (
            "cus_substituto"
        )

    finally:
        db.close()
        engine.dispose()
