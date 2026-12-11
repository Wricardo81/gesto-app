
from datetime import datetime, timedelta, timezone
import hashlib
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


@pytest.fixture
def engine():
    banco = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(banco, "connect")
    def habilitar_fk(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    assert banco.dialect.name == "sqlite"
    assert banco.url.database in (None, "", ":memory:")

    ContaClienteFinal.__table__.create(bind=banco)
    TokenConfirmacaoEmailCliente.__table__.create(bind=banco)
    Consentimento.__table__.create(bind=banco)

    try:
        yield banco
    finally:
        banco.dispose()


def contagens(engine):
    with Session(engine) as db:
        return (
            db.query(ContaClienteFinal).count(),
            db.query(TokenConfirmacaoEmailCliente).count(),
            db.query(Consentimento).count(),
        )


def cadastrar_prototipo(
    engine,
    envio,
    *,
    falhar_em=None,
    tipo_extra=None,
    marketing=False,
):
    """
    Prototipo transacional, NAO substitui o
    servico de cadastro em producao.
    """
    agora = datetime.now(timezone.utc).replace(tzinfo=None)

    with Session(engine) as db:
        with db.begin():
            conta = ContaClienteFinal(
                nome="Cliente Transacao 588",
                email="transacao588@example.com",
                telefone="81999998888",
                senha_hash="hash-ficticio-apenas-teste",
                email_confirmado_em=None,
                ativo=True,
                criado_em=agora,
                atualizado_em=agora,
            )

            db.add(conta)
            db.flush()

            assert conta.id is not None

            if falhar_em == "apos_conta":
                raise RuntimeError("Falha simulada apos conta.")

            dados = [
                ("termos_uso", True),
                ("politica_privacidade", True),
                ("marketing_whatsapp", marketing),
            ]

            if tipo_extra:
                dados.append((tipo_extra, True))

            for tipo, aceito in dados:
                db.add(
                    Consentimento(
                        conta_cliente_id=conta.id,
                        tipo=tipo,
                        versao_documento="rascunho-588",
                        aceito=aceito,
                        origem="cadastro_web_teste",
                    )
                )

            db.flush()

            token_ficticio = "token-somente-para-teste-588"

            db.add(
                TokenConfirmacaoEmailCliente(
                    conta_cliente_id=conta.id,
                    token_hash=hashlib.sha256(
                        token_ficticio.encode("ascii")
                    ).hexdigest(),
                    criado_em=agora,
                    expira_em=agora + timedelta(minutes=30),
                    utilizado_em=None,
                )
            )

            db.flush()

            if falhar_em == "apos_token":
                raise RuntimeError("Falha simulada apos token.")

            conta_id = conta.id

        # Este ponto so e alcancado depois do commit.
        assert contagens(engine) == (1, 1, 3)
        envio()

    return conta_id


def test_588_commit_unico_e_envio_posterior(engine):
    envio = Mock()

    conta_id = cadastrar_prototipo(engine, envio)

    assert conta_id > 0
    assert contagens(engine) == (1, 1, 3)
    envio.assert_called_once()

    with Session(engine) as db:
        conta = db.get(ContaClienteFinal, conta_id)
        assert conta.email_confirmado_em is None


def test_588_rollback_apos_conta(engine):
    envio = Mock()

    with pytest.raises(RuntimeError):
        cadastrar_prototipo(
            engine, envio, falhar_em="apos_conta"
        )

    assert contagens(engine) == (0, 0, 0)
    envio.assert_not_called()


def test_588_rollback_apos_token(engine):
    envio = Mock()

    with pytest.raises(RuntimeError):
        cadastrar_prototipo(
            engine, envio, falhar_em="apos_token"
        )

    assert contagens(engine) == (0, 0, 0)
    envio.assert_not_called()


def test_588_restricao_consentimento_reverte_tudo(engine):
    envio = Mock()

    with pytest.raises(IntegrityError):
        cadastrar_prototipo(
            engine, envio, tipo_extra="tipo_desconhecido"
        )

    assert contagens(engine) == (0, 0, 0)
    envio.assert_not_called()


def test_588_marketing_opcional_desmarcado(engine):
    envio = Mock()

    cadastrar_prototipo(engine, envio, marketing=False)

    with Session(engine) as db:
        marketing = (
            db.query(Consentimento)
            .filter_by(tipo="marketing_whatsapp")
            .one()
        )

        assert marketing.aceito is False

    envio.assert_called_once()
