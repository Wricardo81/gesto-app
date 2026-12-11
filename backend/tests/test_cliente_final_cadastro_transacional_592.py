
from unittest.mock import Mock

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from cliente_final_consentimento_rascunho_585 import (
    ConsentimentoClienteFinalRascunho585 as Consentimento,
)
from cliente_final_cadastro_transacional_rascunho_592 import (
    FalhaEnvioExperimental,
    cadastrar_experimental,
)


@pytest.fixture
def engine():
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
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)
    Consentimento.__table__.create(bind=engine)

    try:
        yield engine
    finally:
        engine.dispose()


def contar(engine):
    with Session(engine) as db:
        return (
            db.query(ContaClienteFinal).count(),
            db.query(TokenConfirmacaoEmailCliente).count(),
            db.query(Consentimento).count(),
        )


def executar(engine, envio, **opcoes):
    with Session(engine) as db:
        return cadastrar_experimental(
            db=db,
            nome="Cliente Transacional",
            email="transacao592@example.com",
            senha="SenhaSegura592!",
            telefone="81999998888",
            aceite_termos=opcoes.pop("aceite_termos", True),
            ciencia_privacidade=opcoes.pop("ciencia_privacidade", True),
            marketing=opcoes.pop("marketing", False),
            enviar_simulado=envio,
            **opcoes,
        )


def test_592_sucesso_com_servicos_reais(engine):
    envio = Mock(return_value={"accepted": True})

    resultado = executar(engine, envio)

    assert resultado["email_confirmado"] is False
    assert contar(engine) == (1, 1, 3)

    with Session(engine) as db:
        conta = db.query(ContaClienteFinal).one()
        token = db.query(TokenConfirmacaoEmailCliente).one()
        registros = db.query(Consentimento).all()

        assert conta.telefone == "81999998888"
        assert conta.email_confirmado_em is None
        assert conta.senha_hash != "SenhaSegura592!"
        assert len(token.token_hash) == 64
        assert token.conta_cliente_id == conta.id
        assert all(item.registrado_em for item in registros)

        marketing = next(
            item for item in registros
            if item.tipo == "marketing_whatsapp"
        )
        assert marketing.aceito is False

    envio.assert_called_once()
    assert envio.call_args.kwargs["token"]
    assert "token" not in resultado
    assert "senha" not in resultado


@pytest.mark.parametrize("ponto", ["conta", "token"])
def test_592_rollback_integral(engine, ponto):
    envio = Mock(return_value={"accepted": True})

    with pytest.raises(RuntimeError):
        executar(engine, envio, falhar_apos=ponto)

    assert contar(engine) == (0, 0, 0)
    envio.assert_not_called()


def test_592_consentimento_invalido_reverte_tudo(engine):
    envio = Mock(return_value={"accepted": True})

    with pytest.raises(IntegrityError):
        executar(engine, envio, tipo_extra="tipo_invalido")

    assert contar(engine) == (0, 0, 0)
    envio.assert_not_called()


def test_592_falha_envio_preserva_conta(engine):
    envio = Mock(return_value={"accepted": False})

    with pytest.raises(FalhaEnvioExperimental):
        executar(engine, envio, marketing=True)

    assert contar(engine) == (1, 1, 3)
    envio.assert_called_once()

    with Session(engine) as db:
        conta = db.query(ContaClienteFinal).one()
        assert conta.email_confirmado_em is None

        marketing = db.query(Consentimento).filter_by(
            tipo="marketing_whatsapp"
        ).one()
        assert marketing.aceito is True
