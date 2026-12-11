
from sqlalchemy.orm import Session
import pytest

import cliente_final_uso_unico_rascunho_608 as modulo_608

# Ambas as fixtures devem estar disponiveis ao Pytest.
from test_cliente_final_marketing_historico_602 import (
    ambiente_602,
)

from test_cliente_final_uso_unico_608 import (
    ambiente_608,
    emitir,
    registrar,
    total_usos,
    historico,
)


def test_612_falha_consentimento_reverte_nonce(
    ambiente_608,
    monkeypatch,
):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    def falhar_consentimento(**kwargs):
        raise RuntimeError("Falha simulada no consentimento")

    with monkeypatch.context() as contexto:
        contexto.setattr(
            modulo_608,
            "registrar_autorizacao_apresentada",
            falhar_consentimento,
        )

        with Session(engine) as db:
            with pytest.raises(RuntimeError):
                with db.begin():
                    registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        assert total_usos(db) == 0
        assert historico(db, ids[0]) == []


def test_612_comprovante_reutilizavel_apos_falha(
    ambiente_608,
    monkeypatch,
):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    def falhar_consentimento(**kwargs):
        raise RuntimeError("Falha simulada")

    with monkeypatch.context() as contexto:
        contexto.setattr(
            modulo_608,
            "registrar_autorizacao_apresentada",
            falhar_consentimento,
        )

        with Session(engine) as db:
            with pytest.raises(RuntimeError):
                with db.begin():
                    registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        with db.begin():
            registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        assert total_usos(db) == 1
        assert len(historico(db, ids[0])) == 1


def test_612_duplicidade_nao_apaga_consentimento(
    ambiente_608,
):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    with Session(engine) as db:
        with db.begin():
            registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        with pytest.raises(modulo_608.ComprovanteJaUtilizado608):
            with db.begin():
                registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        assert total_usos(db) == 1
        registros = historico(db, ids[0])
        assert len(registros) == 1
        assert registros[0].aceito is True


def test_612_comprovante_outra_conta_nao_consume(
    ambiente_608,
):
    engine, ids = ambiente_608
    comprovante = emitir(ids[0])

    with Session(engine) as db:
        with pytest.raises(ValueError):
            with db.begin():
                registrar(db, ids[1], comprovante)

    with Session(engine) as db:
        assert total_usos(db) == 0
        assert historico(db, ids[0]) == []
        assert historico(db, ids[1]) == []

    with Session(engine) as db:
        with db.begin():
            registrar(db, ids[0], comprovante)

    with Session(engine) as db:
        assert total_usos(db) == 1
        assert len(historico(db, ids[0])) == 1
        assert historico(db, ids[1]) == []
