"""Testes da emissao opcional na rota publica."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from routers import agendamento_router as router
from services.acesso_individual_cliente_service import (
    validar_credencial_acesso_individual,
)


CHAVE = "chave-exclusiva-de-teste-com-mais-de-32-caracteres"
TENANT = "empresa-teste"
CODIGO = "reserva-abc123"


@pytest.fixture
def ambiente(monkeypatch):
    empresa = SimpleNamespace(slug=TENANT)

    consulta = Mock()
    consulta.filter.return_value.first.return_value = empresa

    db = Mock()
    db.query.return_value = consulta

    monkeypatch.setattr(
        router,
        "validar_empresa_pode_operar",
        lambda **kwargs: None,
    )

    criacao = Mock(return_value={
        "codigo_publico": CODIGO,
        "status": "confirmado",
    })

    monkeypatch.setattr(
        router.agendamento_service,
        "criar_novo_agendamento_publico",
        criacao,
    )

    return db, criacao, monkeypatch


def configurar(monkeypatch, chave):
    monkeypatch.setattr(
        router,
        "get_settings",
        lambda: SimpleNamespace(
            cliente_acesso_individual_secret_key=chave
        ),
    )


def executar(db):
    return router.confirmar_agendamento(
        tenant_slug=TENANT,
        dados=SimpleNamespace(),
        db=db,
    )


def test_sem_chave_preserva_resposta_original(ambiente):
    db, criacao, monkeypatch = ambiente
    configurar(monkeypatch, "")

    resposta = executar(db)

    assert resposta["codigo_publico"] == CODIGO
    assert "acesso_individual" not in resposta
    criacao.assert_called_once()


def test_chave_valida_emite_credencial(ambiente):
    db, criacao, monkeypatch = ambiente
    configurar(monkeypatch, CHAVE)

    resposta = executar(db)

    acesso = resposta["acesso_individual"]

    assert acesso["expires_in"] == 900

    assert validar_credencial_acesso_individual(
        credencial=acesso["credencial"],
        tenant_slug=TENANT,
        codigo_publico=CODIGO,
        chave_secreta=CHAVE,
    )


def test_credencial_nao_autoriza_outro_agendamento(ambiente):
    db, _, monkeypatch = ambiente
    configurar(monkeypatch, CHAVE)

    resposta = executar(db)

    assert not validar_credencial_acesso_individual(
        credencial=resposta["acesso_individual"]["credencial"],
        tenant_slug=TENANT,
        codigo_publico="outra-reserva",
        chave_secreta=CHAVE,
    )


def test_credencial_nao_autoriza_outro_tenant(ambiente):
    db, _, monkeypatch = ambiente
    configurar(monkeypatch, CHAVE)

    resposta = executar(db)

    assert not validar_credencial_acesso_individual(
        credencial=resposta["acesso_individual"]["credencial"],
        tenant_slug="outra-empresa",
        codigo_publico=CODIGO,
        chave_secreta=CHAVE,
    )


def test_falha_de_criacao_nao_emite_credencial(ambiente):
    db, criacao, monkeypatch = ambiente
    configurar(monkeypatch, CHAVE)

    criacao.side_effect = RuntimeError(
        "Falha simulada de persistencia"
    )

    with pytest.raises(RuntimeError):
        executar(db)


def test_chave_curta_nao_gera_credencial(ambiente):
    db, _, monkeypatch = ambiente
    configurar(monkeypatch, "curta")

    with pytest.raises(ValueError):
        executar(db)
