import runpy
from pathlib import Path

import pytest


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_ordem_eventos_financeiros.py"
)


def cenario():
    # Reutiliza o simulador aprovado na Fatia 392.
    # run_path nao executa o pytest nem importa o router.
    namespace = runpy.run_path(str(BASE))
    return namespace["criar_cenario"]()


def test_assinatura_sem_commit_interno():
    empresa, banco, assinatura, _, trial, _ = cenario()

    assinatura(banco, trial, commit=False)

    assert empresa.status_assinatura == "trialing"
    assert empresa.status_pagamento == "trial"
    assert banco.commits == 0

    banco.commit()
    assert banco.commits == 1


def test_invoice_sem_commit_interno():
    empresa, banco, _, fatura, _, paga = cenario()

    fatura(banco, paga, commit=False)

    assert empresa.status_pagamento == "em_dia"
    assert empresa.ultima_cobranca_status == "paid"
    assert banco.commits == 0

    banco.commit()
    assert banco.commits == 1


def test_assinatura_direta_preserva_commit():
    empresa, banco, assinatura, _, trial, _ = cenario()

    assinatura(banco, trial)

    assert empresa.status_assinatura == "trialing"
    assert banco.commits == 1


def test_invoice_direta_preserva_commit():
    empresa, banco, _, fatura, _, paga = cenario()

    fatura(banco, paga)

    assert empresa.ultima_cobranca_status == "paid"
    assert banco.commits == 1


def test_erro_no_historico_nao_confirma_assinatura():
    empresa, banco, assinatura, _, trial, _ = cenario()

    # A funcao extraida conserva suas referencias globais.
    ambiente = assinatura.__globals__
    original = ambiente["registrar_evento_ciclo_vida_assinatura"]

    def falhar(*args, **kwargs):
        raise RuntimeError("Falha simulada no historico")

    ambiente["registrar_evento_ciclo_vida_assinatura"] = falhar

    try:
        with pytest.raises(RuntimeError, match="Falha simulada"):
            assinatura(banco, trial, commit=False)
    finally:
        ambiente["registrar_evento_ciclo_vida_assinatura"] = original

    assert banco.commits == 0


def test_erro_no_historico_nao_confirma_invoice():
    empresa, banco, _, fatura, _, paga = cenario()

    ambiente = fatura.__globals__
    original = ambiente["registrar_evento_ciclo_vida_assinatura"]

    def falhar(*args, **kwargs):
        raise RuntimeError("Falha simulada no historico")

    ambiente["registrar_evento_ciclo_vida_assinatura"] = falhar

    try:
        with pytest.raises(RuntimeError, match="Falha simulada"):
            fatura(banco, paga, commit=False)
    finally:
        ambiente["registrar_evento_ciclo_vida_assinatura"] = original

    assert banco.commits == 0
