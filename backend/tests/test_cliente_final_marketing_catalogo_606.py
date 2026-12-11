
from dataclasses import replace
from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session

from test_cliente_final_marketing_historico_602 import (
    ambiente_602,
    historico,
)

from cliente_final_marketing_catalogo_rascunho_606 import (
    preparar_texto_marketing,
    validar_texto_marketing,
    registrar_decisao_com_catalogo,
)

from cliente_final_marketing_historico_rascunho_602 import (
    consultar_autorizacao_marketing,
)


TEXTO = "Aceito receber mensagens promocionais de teste."


def documento_teste(publicado=False):
    documento = preparar_texto_marketing(
        versao="marketing-teste-606",
        conteudo=TEXTO,
    )

    if publicado:
        # Estado simulado exclusivamente no teste.
        documento = replace(
            documento,
            estado="publicado",
        )

    return documento


def registrar_com_documento(db, conta_id, documento, texto=TEXTO):
    return registrar_decisao_com_catalogo(
        db=db,
        conta_cliente_id=conta_id,
        autorizado=True,
        documento=documento,
        conteudo_exibido=texto,
        origem="teste_local",
    )


def test_606_rascunho_nao_autoriza(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        with pytest.raises(ValueError):
            registrar_com_documento(
                db,
                ids[0],
                documento_teste(),
            )

        assert historico(db, ids[0]) == []
        assert consultar_autorizacao_marketing(
            db=db,
            conta_cliente_id=ids[0],
        ) is False


def test_606_versao_servidor_registrada(ambiente_602):
    engine, ids = ambiente_602
    documento = documento_teste(publicado=True)

    with Session(engine) as db:
        registrar_com_documento(db, ids[0], documento)
        db.commit()

    with Session(engine) as db:
        registros = historico(db, ids[0])

        assert len(registros) == 1
        assert registros[0].versao_documento == (
            "marketing-teste-606"
        )
        assert registros[0].aceito is True

        assert consultar_autorizacao_marketing(
            db=db,
            conta_cliente_id=ids[0],
        ) is True


def test_606_conteudo_diferente_bloqueado(ambiente_602):
    engine, ids = ambiente_602
    documento = documento_teste(publicado=True)

    with Session(engine) as db:
        with pytest.raises(ValueError):
            registrar_com_documento(
                db,
                ids[0],
                documento,
                texto="Texto diferente.",
            )

        assert historico(db, ids[0]) == []


def test_606_hash_modificado_bloqueado(ambiente_602):
    engine, ids = ambiente_602
    documento = replace(
        documento_teste(publicado=True),
        hash_conteudo="0" * 64,
    )

    with Session(engine) as db:
        with pytest.raises(ValueError):
            registrar_com_documento(db, ids[0], documento)

        assert historico(db, ids[0]) == []


def test_606_validacao_sem_efeitos_colaterais(ambiente_602):
    engine, ids = ambiente_602
    documento = documento_teste(publicado=True)
    envio = Mock()

    assert validar_texto_marketing(
        documento=documento,
        conteudo_exibido=TEXTO,
    ) == "marketing-teste-606"

    with Session(engine) as db:
        registro = registrar_com_documento(
            db,
            ids[0],
            documento,
        )

        assert registro.id is not None
        assert len(historico(db, ids[0])) == 1

        db.rollback()

    with Session(engine) as db:
        assert historico(db, ids[0]) == []
        assert consultar_autorizacao_marketing(
            db=db,
            conta_cliente_id=ids[0],
        ) is False

    envio.assert_not_called()
