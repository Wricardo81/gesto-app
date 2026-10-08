import json

import pytest

import models
from services.ciclo_vida_assinatura_service import (
    EstadoAssinatura,
    capturar_estado_assinatura,
    estado_assinatura_mudou,
    registrar_evento_ciclo_vida_assinatura,
)


class FakeSession:
    def __init__(self):
        self.added = []

    def add(self, obj):
        self.added.append(obj)


class FakeBarbearia:
    id = 7
    slug = "empresa-teste"
    status_assinatura = "trial"
    status_pagamento = "teste"
    plano_codigo = "teste"
    plano_periodicidade = "teste"
    plano_ativo = True
    valor_mensal = 99.0


def test_captura_estado_atual_da_assinatura():
    estado = capturar_estado_assinatura(
        FakeBarbearia()
    )

    assert estado == EstadoAssinatura(
        status_assinatura="trial",
        status_pagamento="teste",
        plano_codigo="teste",
        plano_periodicidade="teste",
        plano_ativo=True,
        valor_mensal=99.0,
    )


def test_detecta_mudanca_de_estado():
    anterior = EstadoAssinatura(
        "trial",
        "teste",
        "teste",
        "teste",
        True,
        99.0,
    )

    novo = EstadoAssinatura(
        "active",
        "em_dia",
        "profissional_mensal",
        "mensal",
        True,
        99.0,
    )

    assert estado_assinatura_mudou(
        anterior,
        novo,
    ) is True


def test_estado_igual_nao_mudou():
    estado = EstadoAssinatura(
        "active",
        "em_dia",
        "profissional",
        "mensal",
        True,
        99.0,
    )

    assert estado_assinatura_mudou(
        estado,
        estado,
    ) is False


def test_nao_registra_evento_sem_mudanca_por_padrao():
    db = FakeSession()
    barbearia = FakeBarbearia()

    estado = capturar_estado_assinatura(
        barbearia
    )

    evento = registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento="sincronizacao",
        origem="teste",
        estado_anterior=estado,
        estado_novo=estado,
    )

    assert evento is None
    assert db.added == []


def test_registra_evento_com_antes_e_depois():
    db = FakeSession()
    barbearia = FakeBarbearia()

    anterior = EstadoAssinatura(
        "trial",
        "teste",
        "teste",
        "teste",
        True,
        99.0,
    )

    novo = EstadoAssinatura(
        "active",
        "em_dia",
        "profissional",
        "mensal",
        True,
        99.0,
    )

    evento = registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento="assinatura_ativada",
        origem="stripe",
        estado_anterior=anterior,
        estado_novo=novo,
        referencia_externa="sub_123",
        detalhes={
            "motivo": "checkout",
        },
    )

    assert evento is not None
    assert len(db.added) == 1
    assert db.added[0] is evento

    assert evento.barbearia_id == 7
    assert evento.tenant_slug == "empresa-teste"
    assert evento.tipo_evento == "assinatura_ativada"
    assert evento.origem == "stripe"

    assert evento.status_assinatura_anterior == "trial"
    assert evento.status_assinatura_novo == "active"

    assert evento.status_pagamento_anterior == "teste"
    assert evento.status_pagamento_novo == "em_dia"

    assert evento.plano_codigo_anterior == "teste"
    assert evento.plano_codigo_novo == "profissional"

    assert evento.referencia_externa == "sub_123"

    detalhes = json.loads(
        evento.detalhes
    )

    assert detalhes["motivo"] == "checkout"


def test_pode_registrar_evento_sem_alteracao_quando_explicito():
    db = FakeSession()
    barbearia = FakeBarbearia()

    estado = capturar_estado_assinatura(
        barbearia
    )

    evento = registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento="snapshot",
        origem="sistema",
        estado_anterior=estado,
        estado_novo=estado,
        registrar_sem_alteracao=True,
    )

    assert evento is not None
    assert len(db.added) == 1


def test_tipo_evento_obrigatorio():
    db = FakeSession()
    barbearia = FakeBarbearia()

    estado = capturar_estado_assinatura(
        barbearia
    )

    with pytest.raises(
        ValueError,
        match="tipo_evento",
    ):
        registrar_evento_ciclo_vida_assinatura(
            db,
            barbearia=barbearia,
            tipo_evento="",
            origem="teste",
            estado_anterior=estado,
        )


def test_origem_obrigatoria():
    db = FakeSession()
    barbearia = FakeBarbearia()

    estado = capturar_estado_assinatura(
        barbearia
    )

    with pytest.raises(
        ValueError,
        match="origem",
    ):
        registrar_evento_ciclo_vida_assinatura(
            db,
            barbearia=barbearia,
            tipo_evento="teste",
            origem="",
            estado_anterior=estado,
        )


def test_modelo_retorno_e_evento_correto():
    db = FakeSession()
    barbearia = FakeBarbearia()

    anterior = capturar_estado_assinatura(
        barbearia
    )

    novo = EstadoAssinatura(
        "desativada",
        "cancelado",
        "teste",
        "teste",
        False,
        99.0,
    )

    evento = registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento="cancelamento_manual",
        origem="saas_master",
        estado_anterior=anterior,
        estado_novo=novo,
    )

    assert isinstance(
        evento,
        models.EventoCicloVidaAssinatura,
    )
