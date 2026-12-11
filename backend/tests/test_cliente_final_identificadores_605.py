
import pytest
from sqlalchemy.orm import Session

from test_cliente_final_marketing_historico_602 import (
    ambiente_602,
    historico,
)

from cliente_final_marketing_historico_rascunho_602 import (
    registrar_decisao_marketing,
)


@pytest.mark.parametrize(
    "versao,origem",
    [
        ("v" * 81, "cadastro_web_teste"),
        ("texto-605", "o" * 61),
        ("texto-605\nalterado", "cadastro_web_teste"),
        ("texto-605", "cadastro\tweb"),
    ],
)
def test_605_rejeita_identificador_invalido(
    ambiente_602,
    versao,
    origem,
):
    engine, ids = ambiente_602

    with Session(engine) as db:
        with pytest.raises(ValueError):
            registrar_decisao_marketing(
                db=db,
                conta_cliente_id=ids[0],
                autorizado=True,
                versao_texto=versao,
                origem=origem,
            )

        assert historico(db, ids[0]) == []
        db.rollback()

    with Session(engine) as db:
        assert historico(db, ids[0]) == []


def test_605_aceita_limites_e_preserva_dados(ambiente_602):
    engine, ids = ambiente_602

    versao = "v" * 80
    origem = "o" * 60

    with Session(engine) as db:
        registrar_decisao_marketing(
            db=db,
            conta_cliente_id=ids[0],
            autorizado=False,
            versao_texto=versao,
            origem=origem,
        )
        db.commit()

    with Session(engine) as db:
        registros = historico(db, ids[0])

        assert len(registros) == 1
        assert registros[0].versao_documento == versao
        assert registros[0].origem == origem
        assert registros[0].aceito is False
