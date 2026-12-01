"""Testes da autorizacao individual de consulta."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from routers import agendamento_router as router
from services.acesso_individual_cliente_service import (
    gerar_credencial_acesso_individual,
)


CHAVE = "chave-de-teste-isolada-com-mais-de-32-caracteres"
TENANT = "empresa-teste"
CODIGO = "reserva-123"


@pytest.fixture
def ambiente(monkeypatch):
    agendamento = SimpleNamespace(
        codigo_publico=CODIGO,
        barbearia_slug=TENANT,
    )

    consulta = Mock()
    consulta.filter.return_value.first.return_value = agendamento

    db = Mock()
    db.query.return_value = consulta

    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: SimpleNamespace(
            cliente_acesso_individual_secret_key=CHAVE
        ),
    )

    monkeypatch.setattr(
        router,
        "obter_configuracao_cancelamento",
        lambda *args, **kwargs: 24,
    )

    monkeypatch.setattr(
        router,
        "serializar_agendamento_publico",
        lambda item: {"codigo_publico": item.codigo_publico},
    )

    monkeypatch.setattr(
        router,
        "calcular_permissao_cancelamento_cliente",
        lambda *args: {"pode_cancelar": True},
    )

    monkeypatch.setattr(
        router,
        "calcular_permissao_reagendamento_cliente",
        lambda *args: {"pode_reagendar": True},
    )

    return db


def token(
    tenant=TENANT,
    codigo=CODIGO,
    agora=None,
    validade=900,
):
    return gerar_credencial_acesso_individual(
        tenant_slug=tenant,
        codigo_publico=codigo,
        chave_secreta=CHAVE,
        validade_segundos=validade,
        **({"agora": agora} if agora is not None else {}),
    )


def consultar(db, autorizacao=None):
    return router.obter_agendamento_cliente_publico(
        tenant_slug=TENANT,
        codigo_publico=CODIGO,
        db=db,
        autorizacao_cliente=autorizacao,
    )


def rejeitado(db, autorizacao):
    with pytest.raises(HTTPException) as erro:
        consultar(db, autorizacao)

    assert erro.value.status_code == 403


def test_credencial_valida_autoriza_consulta(ambiente):
    resposta = consultar(
        ambiente,
        f"Bearer {token()}",
    )

    assert resposta["agendamento"]["codigo_publico"] == CODIGO


def test_sem_credencial_rejeita_consulta(ambiente):
    rejeitado(ambiente, None)


def test_credencial_inventada_rejeitada(ambiente):
    rejeitado(ambiente, "Bearer token-inventado")


def test_token_de_outro_tenant_rejeitado(ambiente):
    rejeitado(
        ambiente,
        f"Bearer {token(tenant='outra-empresa')}",
    )


def test_token_de_outro_agendamento_rejeitado(ambiente):
    rejeitado(
        ambiente,
        f"Bearer {token(codigo='outra-reserva')}",
    )


def test_token_expirado_rejeitado(ambiente):
    rejeitado(
        ambiente,
        f"Bearer {token(agora=1000, validade=60)}",
    )


def test_codigo_publico_isolado_rejeitado(ambiente):
    rejeitado(ambiente, f"Bearer {CODIGO}")


def test_esquema_incorreto_rejeitado(ambiente):
    rejeitado(ambiente, f"Basic {token()}")


def test_sem_chave_bloqueia_consulta(ambiente, monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: SimpleNamespace(
            cliente_acesso_individual_secret_key=""
        ),
    )

    with pytest.raises(HTTPException) as erro:
        consultar(ambiente, None)

    assert erro.value.status_code == 503
