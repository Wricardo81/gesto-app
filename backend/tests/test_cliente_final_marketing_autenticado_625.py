
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import cliente_final_marketing_autenticado_rascunho_625 as modulo

from cliente_final_marketing_autenticado_rascunho_625 import (
    IdentidadeMarketingInvalida625,
    autorizar_marketing_autenticado_625,
)


AGORA = datetime(2026, 12, 1, tzinfo=timezone.utc)


def conta_valida(**alteracoes):
    dados = {
        "id": 42,
        "ativo": True,
        "email_confirmado_em": AGORA,
    }
    dados.update(alteracoes)
    return SimpleNamespace(**dados)


def executar(
    monkeypatch,
    *,
    conta=None,
    autorizado=True,
    validador=None,
    em_transacao=True,
):
    db = Mock()
    db.in_transaction.return_value = em_transacao

    if validador is None:
        validador = Mock(
            return_value=conta if conta is not None
            else conta_valida()
        )

    consumir = Mock(return_value={"registrado": True})

    monkeypatch.setattr(
        modulo,
        "registrar_autorizacao_uso_unico",
        consumir,
    )

    def chamar():
        return autorizar_marketing_autenticado_625(
            db=db,
            credenciais="credencial-ficticia",
            validar_sessao_servidor=validador,
            autorizado=autorizado,
            comprovante="comprovante-ficticio",
            documento="documento-ficticio",
            segredo=b"x" * 32,
            agora=AGORA,
        )

    return chamar, consumir, validador, db


def test_625_identidade_vem_do_validador(
    monkeypatch,
):
    chamar, consumir, validador, db = executar(
        monkeypatch,
        conta=conta_valida(id=42),
    )

    resultado = chamar()

    assert resultado == {"registrado": True}

    validador.assert_called_once_with(
        db=db,
        credenciais="credencial-ficticia",
    )

    consumir.assert_called_once()

    argumentos = consumir.call_args.kwargs
    assert argumentos["conta_cliente_id"] == 42
    assert argumentos["autorizado"] is True


def test_625_sessao_invalida_bloqueada(
    monkeypatch,
):
    for conta in (
        None,
        conta_valida(id=0),
        conta_valida(id=True),
        conta_valida(ativo=False),
        conta_valida(email_confirmado_em=None),
    ):
        validador = Mock(return_value=conta)

        chamar, consumir, _, _ = executar(
            monkeypatch,
            validador=validador,
        )

        with pytest.raises(
            IdentidadeMarketingInvalida625
        ):
            chamar()

        consumir.assert_not_called()


def test_625_autorizacao_nao_explicita_bloqueada(
    monkeypatch,
):
    for valor in (False, None, 1, "true"):
        chamar, consumir, validador, _ = executar(
            monkeypatch,
            autorizado=valor,
        )

        with pytest.raises(ValueError):
            chamar()

        consumir.assert_not_called()
        validador.assert_not_called()


def test_625_sem_transacao_nao_consume_comprovante(
    monkeypatch,
):
    chamar, consumir, validador, _ = executar(
        monkeypatch,
        em_transacao=False,
    )

    with pytest.raises(
        ValueError,
        match="Transacao ativa",
    ):
        chamar()

    validador.assert_called_once()
    consumir.assert_not_called()
