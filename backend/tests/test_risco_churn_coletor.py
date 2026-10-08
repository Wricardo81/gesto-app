from datetime import datetime, timedelta

import models

from services.risco_churn_service import (
    avaliar_risco_churn_tenant,
    coletar_sinais_risco_churn,
)


class FakeScalarQuery:
    def __init__(self, valor):
        self.valor = valor

    def filter(self, *args):
        return self

    def scalar(self):
        return self.valor


class FakeSession:
    def __init__(self, valores):
        self.valores = list(
            valores
        )

    def query(self, *args):
        if not self.valores:
            raise AssertionError(
                "Consulta extra inesperada."
            )

        return FakeScalarQuery(
            self.valores.pop(0)
        )


class FakeBarbearia:
    id = 1
    slug = "tenant-teste"
    plano_ativo = True
    status_assinatura = "active"
    status_pagamento = "em_dia"


def test_coletor_monta_sinais():
    referencia = datetime(
        2026,
        10,
        8,
        12,
        0,
        0,
    )

    ultimo = (
        referencia
        - timedelta(days=3)
    )

    db = FakeSession(
        [
            20,
            3,
            8,
            10,
            ultimo,
        ]
    )

    sinais = coletar_sinais_risco_churn(
        db,
        FakeBarbearia(),
        referencia=referencia,
    )

    assert (
        sinais.total_agendamentos_criados
        == 20
    )

    assert sinais.criados_7d == 3
    assert sinais.criados_30d == 8

    assert (
        sinais.criados_30d_anteriores
        == 10
    )

    assert sinais.dias_sem_criacao == 3


def test_coletor_sem_atividade_retorna_none():
    referencia = datetime(
        2026,
        10,
        8,
        12,
        0,
        0,
    )

    db = FakeSession(
        [
            0,
            0,
            0,
            0,
            None,
        ]
    )

    sinais = coletar_sinais_risco_churn(
        db,
        FakeBarbearia(),
        referencia=referencia,
    )

    assert (
        sinais.total_agendamentos_criados
        == 0
    )

    assert sinais.dias_sem_criacao is None


def test_avaliacao_tenant_usa_coletor():
    referencia = datetime(
        2026,
        10,
        8,
        12,
        0,
        0,
    )

    db = FakeSession(
        [
            10,
            2,
            8,
            10,
            referencia
            - timedelta(days=1),
        ]
    )

    resultado = avaliar_risco_churn_tenant(
        db,
        FakeBarbearia(),
        referencia=referencia,
    )

    assert (
        resultado.classificacao_geral
        == "baixo"
    )

    assert (
        resultado.risco_financeiro
        == "saudavel"
    )

    assert (
        resultado.risco_uso
        == "saudavel"
    )


def test_coletor_usa_modelo_agendamento_real():
    assert hasattr(
        models.Agendamento,
        "criado_em",
    )

    assert hasattr(
        models.Agendamento,
        "barbearia_slug",
    )
