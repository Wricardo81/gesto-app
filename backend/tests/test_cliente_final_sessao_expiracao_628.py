
import time

import pytest
from sqlalchemy.orm import Session

from models import ContaClienteFinal
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
)

from test_cliente_final_cadastro_transacional_592 import (
    engine,
)
from test_cliente_final_fluxo_integrado_627 import (
    ambiente_627,
    apresentar,
    autorizar,
    totais,
)


def alterar_conta(engine_local, conta_id, **alteracoes):
    with Session(engine_local) as db:
        with db.begin():
            conta = db.get(ContaClienteFinal, conta_id)
            assert conta is not None

            for campo, valor in alteracoes.items():
                setattr(conta, campo, valor)


def test_628_versao_sessao_revogada(
    ambiente_627,
):
    engine_local, criar, documento = ambiente_627

    conta_id, token = criar("cliente628a@example.com")
    agora = int(time.time())

    comprovante = apresentar(documento, conta_id, agora)

    with Session(engine_local) as db:
        conta = db.get(ContaClienteFinal, conta_id)
        versao_anterior = conta.sessao_versao

    alterar_conta(
        engine_local,
        conta_id,
        sessao_versao=versao_anterior + 1,
    )

    with pytest.raises(CredenciaisClienteInvalidas):
        autorizar(
            engine_local, token, comprovante, documento, agora
        )

    assert totais(engine_local, conta_id) == (0, 0)


def test_628_conta_desativada(
    ambiente_627,
):
    engine_local, criar, documento = ambiente_627

    conta_id, token = criar("cliente628b@example.com")
    agora = int(time.time())
    comprovante = apresentar(documento, conta_id, agora)

    alterar_conta(
        engine_local,
        conta_id,
        ativo=False,
    )

    with pytest.raises(CredenciaisClienteInvalidas):
        autorizar(
            engine_local, token, comprovante, documento, agora
        )

    assert totais(engine_local, conta_id) == (0, 0)


def test_628_email_sem_confirmacao(
    ambiente_627,
):
    engine_local, criar, documento = ambiente_627

    conta_id, token = criar("cliente628c@example.com")
    agora = int(time.time())
    comprovante = apresentar(documento, conta_id, agora)

    alterar_conta(
        engine_local,
        conta_id,
        email_confirmado_em=None,
    )

    with pytest.raises(CredenciaisClienteInvalidas):
        autorizar(
            engine_local, token, comprovante, documento, agora
        )

    assert totais(engine_local, conta_id) == (0, 0)


def test_628_comprovante_expirado(
    ambiente_627,
):
    engine_local, criar, documento = ambiente_627

    conta_id, token = criar("cliente628d@example.com")
    agora = int(time.time())

    comprovante_antigo = apresentar(
        documento,
        conta_id,
        agora - 3600,
    )

    with pytest.raises(ValueError):
        autorizar(
            engine_local,
            token,
            comprovante_antigo,
            documento,
            agora,
        )

    assert totais(engine_local, conta_id) == (0, 0)

    comprovante_novo = apresentar(
        documento,
        conta_id,
        agora,
    )

    autorizar(
        engine_local,
        token,
        comprovante_novo,
        documento,
        agora,
    )

    assert totais(engine_local, conta_id) == (1, 1)
