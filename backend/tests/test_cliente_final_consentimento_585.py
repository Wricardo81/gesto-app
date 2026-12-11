
from datetime import datetime, timezone

import pytest

from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import ContaClienteFinal

from cliente_final_consentimento_rascunho_585 import (
    ConsentimentoClienteFinalRascunho585 as Consentimento,
)


@pytest.fixture
def banco():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def habilitar_fk(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    ContaClienteFinal.__table__.create(bind=engine)
    Consentimento.__table__.create(bind=engine)

    try:
        yield engine
    finally:
        engine.dispose()


def criar_conta(db):
    momento = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    conta = ContaClienteFinal(
        nome="Cliente Experimental",
        email="consentimento585@example.com",
        telefone="81999998888",
        senha_hash="hash-ficticio-nao-utilizado",
        email_confirmado_em=None,
        ativo=True,
        criado_em=momento,
        atualizado_em=momento,
    )

    db.add(conta)
    db.commit()
    return conta.id


def registrar(db, conta_id, tipo, aceito):
    item = Consentimento(
        conta_cliente_id=conta_id,
        tipo=tipo,
        versao_documento="rascunho-585",
        aceito=aceito,
        origem="cadastro_web_teste",
    )

    db.add(item)
    db.commit()
    return item.id


def test_585_tres_registros_independentes(banco):
    with Session(banco) as db:
        conta_id = criar_conta(db)

        registrar(db, conta_id, "termos_uso", True)
        registrar(
            db, conta_id, "politica_privacidade", True
        )
        registrar(
            db, conta_id, "marketing_whatsapp", False
        )

        registros = db.query(Consentimento).all()

        assert len(registros) == 3
        assert all(
            item.conta_cliente_id == conta_id
            for item in registros
        )
        assert all(
            item.registrado_em is not None
            for item in registros
        )

        marketing = next(
            item for item in registros
            if item.tipo == "marketing_whatsapp"
        )

        assert marketing.aceito is False
        assert marketing.revogado_em is None


def test_585_rejeita_conta_inexistente(banco):
    with Session(banco) as db:
        with pytest.raises(IntegrityError):
            registrar(
                db, 999999, "termos_uso", True
            )


def test_585_rejeita_tipo_desconhecido(banco):
    with Session(banco) as db:
        conta_id = criar_conta(db)

        with pytest.raises(IntegrityError):
            registrar(
                db, conta_id, "tipo_invalido", True
            )


def test_585_registro_de_revogacao(banco):
    with Session(banco) as db:
        conta_id = criar_conta(db)

        item_id = registrar(
            db, conta_id, "marketing_whatsapp", True
        )

        item = db.get(Consentimento, item_id)

        item.revogado_em = (
            datetime.now(timezone.utc)
            .replace(tzinfo=None)
        )

        db.commit()
        db.refresh(item)

        assert item.aceito is True
        assert item.revogado_em is not None
        assert item.registrado_em <= item.revogado_em
