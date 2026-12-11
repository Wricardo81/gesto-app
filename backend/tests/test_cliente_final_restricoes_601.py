
import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import ContaClienteFinal
from cliente_final_consentimento_rascunho_585 import (
    ConsentimentoClienteFinalRascunho585 as Consentimento,
)
from services.conta_cliente_final_service import (
    criar_conta_cliente_final,
)


@pytest.fixture
def ambiente_601():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    @event.listens_for(engine, "connect")
    def habilitar_fk(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    ContaClienteFinal.__table__.create(bind=engine)
    Consentimento.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            conta = criar_conta_cliente_final(
                db=db,
                nome="Cliente Restricoes 601",
                email="restricoes601@example.com",
                senha="SenhaSegura601!",
                telefone="81999998888",
            )
            conta_id = conta.id

        yield engine, conta_id
    finally:
        engine.dispose()


def registrar_601(
    ambiente,
    *,
    tipo,
    aceito,
    origem="cadastro_web_teste",
):
    engine, conta_id = ambiente

    with Session(engine) as db:
        db.add(
            Consentimento(
                conta_cliente_id=conta_id,
                tipo=tipo,
                versao_documento="rascunho-601",
                aceito=aceito,
                origem=origem,
            )
        )

        try:
            db.commit()
        except BaseException:
            db.rollback()
            raise


def test_601_rejeita_termos_sem_aceite(ambiente_601):
    with pytest.raises(IntegrityError):
        registrar_601(
            ambiente_601,
            tipo="termos_uso",
            aceito=False,
        )


def test_601_rejeita_privacidade_sem_ciencia(ambiente_601):
    with pytest.raises(IntegrityError):
        registrar_601(
            ambiente_601,
            tipo="politica_privacidade",
            aceito=False,
        )


@pytest.mark.parametrize("origem", ["", "   "])
def test_601_rejeita_origem_vazia(ambiente_601, origem):
    with pytest.raises(IntegrityError):
        registrar_601(
            ambiente_601,
            tipo="termos_uso",
            aceito=True,
            origem=origem,
        )


def test_601_marketing_false_permitido(ambiente_601):
    registrar_601(
        ambiente_601,
        tipo="marketing_whatsapp",
        aceito=False,
    )

    engine, conta_id = ambiente_601

    with Session(engine) as db:
        registros = db.query(Consentimento).filter_by(
            conta_cliente_id=conta_id,
            tipo="marketing_whatsapp",
        ).all()

        assert len(registros) == 1
        assert registros[0].aceito is False
