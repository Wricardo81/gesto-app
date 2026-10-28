"""
Testes do contrato conservador de reconciliacao.

Somente dados simulados; sem banco ou Stripe.
"""

import ast
from pathlib import Path

import pytest


SERVICO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_reconciliacao.py"
)

arvore = ast.parse(
    SERVICO.read_text(encoding="utf-8-sig")
)

ambiente = {}
exec(
    compile(arvore, str(SERVICO), "exec"),
    ambiente,
)

decidir = ambiente["decidir_reconciliacao_checkout"]


def sessao(**alteracoes):
    dados = {
        "id": "cs_test_001",
        "status": "open",
        "mode": "subscription",
        "metadata": {
            "barbearia_id": "15",
            "tentativa_id": "tentativa_001",
        },
    }
    dados.update(alteracoes)
    return dados


def avaliar(remota=None, **alteracoes):
    dados = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_001",
        "sessao_remota": remota,
        "sessao_id_esperada": None,
    }
    dados.update(alteracoes)
    return decidir(**dados)


@pytest.mark.parametrize(
    "status,esperado",
    [
        ("open", "recuperar_sessao_existente"),
        ("complete", "verificar_assinatura"),
        ("expired", "reconciliacao_manual"),
        ("incomplete", "bloquear"),
        ("unknown", "bloquear"),
        (None, "bloquear"),
    ],
)
def test_estados_remotos_conservadores(status, esperado):
    assert avaliar(sessao(status=status)) == esperado


def test_ausencia_de_sessao_nao_autoriza_recriacao():
    assert avaliar() == "investigacao_pendente"


def test_sessao_esperada_compativel():
    assert avaliar(
        sessao(),
        sessao_id_esperada="cs_test_001",
    ) == "recuperar_sessao_existente"


def test_sessao_esperada_divergente():
    assert avaliar(
        sessao(),
        sessao_id_esperada="cs_test_002",
    ) == "bloquear"


@pytest.mark.parametrize(
    "metadata",
    [
        None,
        {},
        {"barbearia_id": "15"},
        {"tentativa_id": "tentativa_001"},
        {
            "barbearia_id": "16",
            "tentativa_id": "tentativa_001",
        },
        {
            "barbearia_id": "15",
            "tentativa_id": "tentativa_002",
        },
        {
            "barbearia_id": 15,
            "tentativa_id": "tentativa_001",
        },
    ],
)
def test_metadata_invalida_ou_divergente(metadata):
    assert avaliar(
        sessao(metadata=metadata)
    ) == "bloquear"


@pytest.mark.parametrize(
    "campo,valor",
    [
        ("id", None),
        ("id", ""),
        ("id", "sessao_001"),
        ("mode", "payment"),
        ("mode", None),
    ],
)
def test_sessao_remota_invalida(campo, valor):
    assert avaliar(
        sessao(**{campo: valor})
    ) == "bloquear"


@pytest.mark.parametrize(
    "empresa,tentativa",
    [
        (0, "tentativa_001"),
        (True, "tentativa_001"),
        (16, "tentativa_001"),
        (15, "outra_tentativa"),
        (15, ""),
        (15, " tentativa_001"),
    ],
)
def test_identidade_recebida_invalida_ou_divergente(
    empresa, tentativa
):
    assert avaliar(
        sessao(),
        barbearia_id=empresa,
        tentativa_id=tentativa,
    ) == "bloquear"


def test_complete_nao_confirma_pagamento():
    remota = sessao(
        status="complete",
        payment_status="unpaid",
        subscription=None,
    )

    assert avaliar(remota) == "verificar_assinatura"


def test_expired_nao_libera_nova_tentativa():
    assert avaliar(
        sessao(status="expired")
    ) == "reconciliacao_manual"


def test_dados_de_entrada_nao_sao_modificados():
    remota = sessao()
    anterior = remota.copy()
    metadata_anterior = remota["metadata"].copy()

    avaliar(remota)

    assert remota == anterior
    assert remota["metadata"] == metadata_anterior


def test_funcoes_nao_executam_operacoes_externas():
    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "decidir_reconciliacao_checkout"
    )

    chamadas = {
        ast.unparse(no.func)
        for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
    }

    proibidas = {
        "db.execute",
        "db.commit",
        "db.rollback",
        "stripe.checkout.Session.create",
        "stripe.checkout.Session.retrieve",
        "stripe.Subscription.retrieve",
    }

    assert chamadas.isdisjoint(proibidas)


def test_nenhuma_saida_cria_checkout_ou_ativa_plano():
    saidas = [
        avaliar(),
        avaliar(sessao()),
        avaliar(sessao(status="complete")),
        avaliar(sessao(status="expired")),
        avaliar(sessao(status="unknown")),
    ]

    assert "criar_checkout" not in saidas
    assert "criar_sessao" not in saidas
    assert "ativar_plano" not in saidas
    assert "pagamento_confirmado" not in saidas
