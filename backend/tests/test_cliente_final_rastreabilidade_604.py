
from datetime import datetime, timezone

import pytest
from sqlalchemy.orm import Session

from test_cliente_final_marketing_historico_602 import (
    ambiente_602,
    historico,
    registrar,
)

from cliente_final_marketing_historico_rascunho_602 import (
    consultar_autorizacao_marketing,
    registrar_decisao_marketing,
)


def test_604_horario_persistido_proximo_do_utc(ambiente_602):
    engine, ids = ambiente_602

    antes = datetime.now(timezone.utc)

    with Session(engine) as db:
        registrar(db, ids[0], True)
        db.commit()

    depois = datetime.now(timezone.utc)

    with Session(engine) as db:
        registro = historico(db, ids[0])[0]
        horario = registro.registrado_em

        assert isinstance(horario, datetime)

        if horario.tzinfo is None:
            horario = horario.replace(tzinfo=timezone.utc)
        else:
            horario = horario.astimezone(timezone.utc)

        margem_segundos = 2

        assert (
            antes.timestamp() - margem_segundos
            <= horario.timestamp()
            <= depois.timestamp() + margem_segundos
        )


def test_604_mesmo_horario_desempata_por_id(ambiente_602):
    engine, ids = ambiente_602

    instante = datetime(2026, 1, 15, 12, 0, 0)

    with Session(engine) as db:
        primeiro = registrar(db, ids[0], True)
        primeiro.registrado_em = instante
        db.flush()

        segundo = registrar(db, ids[0], False)
        segundo.registrado_em = instante
        db.commit()

    with Session(engine) as db:
        registros = historico(db, ids[0])

        assert len(registros) == 2
        assert registros[0].registrado_em == instante
        assert registros[1].registrado_em == instante
        assert registros[0].id < registros[1].id

        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is False


def test_604_data_prevalece_sobre_id(ambiente_602):
    engine, ids = ambiente_602

    mais_recente = datetime(2026, 2, 20, 12, 0)
    mais_antigo = datetime(2026, 2, 19, 12, 0)

    with Session(engine) as db:
        primeiro = registrar(db, ids[0], True)
        primeiro.registrado_em = mais_recente
        db.flush()

        segundo = registrar(db, ids[0], False)
        segundo.registrado_em = mais_antigo
        db.commit()

    with Session(engine) as db:
        assert consultar_autorizacao_marketing(
            db=db, conta_cliente_id=ids[0]
        ) is True


def test_604_versao_origem_e_validacoes(ambiente_602):
    engine, ids = ambiente_602

    with Session(engine) as db:
        registro = registrar_decisao_marketing(
            db=db,
            conta_cliente_id=ids[0],
            autorizado=False,
            versao_texto="texto-marketing-604",
            origem="cadastro_web_teste",
        )

        assert registro.id is not None
        db.commit()

    with Session(engine) as db:
        registros = historico(db, ids[0])

        assert len(registros) == 1
        assert registros[0].versao_documento == (
            "texto-marketing-604"
        )
        assert registros[0].origem == "cadastro_web_teste"
        assert registros[0].aceito is False

        for versao, origem in (
            ("", "cadastro_web_teste"),
            ("   ", "cadastro_web_teste"),
            ("texto-marketing-604", ""),
            ("texto-marketing-604", "   "),
        ):
            with pytest.raises(ValueError):
                registrar_decisao_marketing(
                    db=db,
                    conta_cliente_id=ids[0],
                    autorizado=True,
                    versao_texto=versao,
                    origem=origem,
                )

        assert len(historico(db, ids[0])) == 1
