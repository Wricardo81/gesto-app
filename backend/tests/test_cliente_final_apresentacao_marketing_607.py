
from dataclasses import replace
from sqlalchemy.orm import Session
import pytest

from test_cliente_final_marketing_historico_602 import (
    ambiente_602,
    historico,
)
from cliente_final_marketing_catalogo_rascunho_606 import (
    preparar_texto_marketing,
)
from cliente_final_apresentacao_marketing_rascunho_607 import (
    apresentar_texto,
    registrar_autorizacao_apresentada,
)


SEGREDO = b"segredo-exclusivo-de-teste-607-com-mais-de-32-bytes"
AGORA = 1790000000


def documento():
    return replace(
        preparar_texto_marketing(
            versao="marketing-simulado-607",
            conteudo="Texto promocional ficticio de teste.",
        ),
        estado="publicado",
    )


def emitir(conta_id, doc=None):
    doc = documento() if doc is None else doc

    return apresentar_texto(
        documento=doc,
        conta_cliente_id=conta_id,
        segredo=SEGREDO,
        agora=AGORA,
    )


def gravar(db, conta_id, recibo, doc=None, autorizado=True, agora=AGORA):
    return registrar_autorizacao_apresentada(
        db=db,
        conta_cliente_id=conta_id,
        autorizado=autorizado,
        comprovante=recibo,
        documento=documento() if doc is None else doc,
        segredo=SEGREDO,
        agora=agora,
    )


def test_607_apresentacao_valida_e_registro(ambiente_602):
    engine, ids = ambiente_602
    resposta = emitir(ids[0])

    assert resposta["texto"] == documento().conteudo
    assert resposta["versao"] == documento().versao

    with Session(engine) as db:
        gravar(db, ids[0], resposta["comprovante"])
        db.commit()

    with Session(engine) as db:
        registros = historico(db, ids[0])
        assert len(registros) == 1
        assert registros[0].aceito is True
        assert registros[0].versao_documento == documento().versao


def test_607_alteracao_de_texto_bloqueada(ambiente_602):
    engine, ids = ambiente_602
    resposta = emitir(ids[0])
    outro_documento = replace(
        documento(),
        conteudo="Outro texto promocional ficticio.",
    )

    with Session(engine) as db:
        with pytest.raises(ValueError):
            gravar(
                db,
                ids[0],
                resposta["comprovante"],
                doc=outro_documento,
            )
        assert historico(db, ids[0]) == []


def test_607_comprovante_expirado(ambiente_602):
    engine, ids = ambiente_602
    recibo = emitir(ids[0])["comprovante"]

    with Session(engine) as db:
        with pytest.raises(ValueError):
            gravar(db, ids[0], recibo, agora=AGORA + 301)
        assert historico(db, ids[0]) == []


def test_607_comprovante_de_outra_conta(ambiente_602):
    engine, ids = ambiente_602
    recibo = emitir(ids[0])["comprovante"]

    with Session(engine) as db:
        with pytest.raises(ValueError):
            gravar(db, ids[1], recibo)
        assert historico(db, ids[0]) == []
        assert historico(db, ids[1]) == []


def test_607_sem_autorizacao_explicita(ambiente_602):
    engine, ids = ambiente_602
    recibo = emitir(ids[0])["comprovante"]

    with Session(engine) as db:
        for valor in (False, None, "true", 1):
            with pytest.raises(ValueError):
                gravar(
                    db,
                    ids[0],
                    recibo,
                    autorizado=valor,
                )

        assert historico(db, ids[0]) == []
