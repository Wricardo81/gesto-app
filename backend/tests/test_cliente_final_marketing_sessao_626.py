
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

import cliente_final_marketing_sessao_rascunho_626 as ponte
import cliente_final_marketing_autenticado_rascunho_625 as adaptador

from cliente_final_marketing_sessao_rascunho_626 import (
    autorizar_marketing_com_sessao_626,
)

from cliente_final_marketing_autenticado_rascunho_625 import (
    IdentidadeMarketingInvalida625,
)


AGORA = datetime(2026, 12, 1, tzinfo=timezone.utc)


def conta(**alteracoes):
    dados = {
        "id": 84,
        "ativo": True,
        "email_confirmado_em": AGORA,
    }
    dados.update(alteracoes)
    return SimpleNamespace(**dados)


@pytest.fixture
def ambiente_626(monkeypatch):
    db = Mock()
    db.in_transaction.return_value = True

    validar = Mock(return_value=conta())
    consumir = Mock(return_value={"registrado": True})

    monkeypatch.setattr(
        ponte,
        "validar_sessao_cliente_final",
        validar,
    )
    monkeypatch.setattr(
        adaptador,
        "registrar_autorizacao_uso_unico",
        consumir,
    )

    return db, validar, consumir


def chamar(db, **alteracoes):
    argumentos = {
        "db": db,
        "token_sessao": "token-ficticio-626",
        "autorizado": True,
        "comprovante": "comprovante-ficticio",
        "documento": "documento-ficticio",
        "segredo": b"x" * 32,
        "agora": AGORA,
    }
    argumentos.update(alteracoes)
    return autorizar_marketing_com_sessao_626(
        **argumentos
    )


def test_626_token_encaminhado_ao_validador_real(
    ambiente_626,
):
    db, validar, consumir = ambiente_626

    resultado = chamar(db)

    assert resultado == {"registrado": True}

    validar.assert_called_once_with(
        db=db,
        token="token-ficticio-626",
    )

    consumir.assert_called_once()

    assert (
        consumir.call_args.kwargs["conta_cliente_id"]
        == 84
    )


def test_626_token_ou_autorizacao_invalidos(
    ambiente_626,
):
    db, validar, consumir = ambiente_626

    casos = (
        {"token_sessao": ""},
        {"token_sessao": "   "},
        {"token_sessao": None},
        {"autorizado": False},
        {"autorizado": 1},
    )

    for caso in casos:
        with pytest.raises(ValueError):
            chamar(db, **caso)

    validar.assert_not_called()
    consumir.assert_not_called()


def test_626_falha_autenticacao_nao_consume(
    ambiente_626,
):
    db, validar, consumir = ambiente_626

    validar.side_effect = ValueError(
        "Sessao revogada ou invalida"
    )

    with pytest.raises(
        ValueError,
        match="Sessao revogada",
    ):
        chamar(db)

    consumir.assert_not_called()

    validar.side_effect = None
    validar.return_value = None

    with pytest.raises(IdentidadeMarketingInvalida625):
        chamar(db)

    consumir.assert_not_called()


def test_626_conta_nao_elegivel_e_transacao(
    ambiente_626,
):
    db, validar, consumir = ambiente_626

    for registro in (
        conta(ativo=False),
        conta(email_confirmado_em=None),
        conta(id=0),
    ):
        validar.return_value = registro

        with pytest.raises(IdentidadeMarketingInvalida625):
            chamar(db)

    consumir.assert_not_called()

    validar.return_value = conta()
    db.in_transaction.return_value = False

    with pytest.raises(
        ValueError,
        match="Transacao ativa",
    ):
        chamar(db)

    consumir.assert_not_called()
