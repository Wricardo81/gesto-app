
"""Testes da verificacao OTP e emissao segura da sessao.

SQLite exclusivamente em memoria.
Nenhum endpoint HTTP ou transporte externo utilizado.
"""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from models import (
    DesafioVerificacaoCliente,
    SessaoVerificadaCliente,
)
from services import cliente_verificacao_service as servico


CHAVE_TESTE = "segredo-exclusivo-de-teste-otp-integrado"
TENANT = "tenant-a"
TELEFONE = "5581999990001"
DESAFIO_ID = "desafio-integrado-001"
CODIGO = "123456"


@pytest.fixture()
def ambiente():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    DesafioVerificacaoCliente.__table__.create(bind=engine)
    SessaoVerificadaCliente.__table__.create(bind=engine)

    momento = datetime.now(UTC).replace(tzinfo=None)

    codigo_hash = servico.calcular_hash_otp(
        codigo=CODIGO,
        tenant_slug=TENANT,
        telefone=TELEFONE,
        desafio_id=DESAFIO_ID,
        chave_secreta=CHAVE_TESTE,
    )

    try:
        with Session(engine) as db:
            db.add(
                DesafioVerificacaoCliente(
                    barbearia_slug=TENANT,
                    telefone_cliente=TELEFONE,
                    desafio_id=DESAFIO_ID,
                    codigo_hash=codigo_hash,
                    criado_em=momento,
                    expira_em=momento + timedelta(minutes=5),
                    tentativas=0,
                )
            )
            db.commit()

            yield db, momento
    finally:
        engine.dispose()


def verificar(db, momento, codigo=CODIGO,
              tenant=TENANT, telefone=TELEFONE):
    return servico.verificar_otp_e_criar_sessao_cliente(
        db=db,
        tenant_slug=tenant,
        telefone=telefone,
        desafio_id=DESAFIO_ID,
        codigo=codigo,
        chave_secreta=CHAVE_TESTE,
        agora=momento,
    )


def test_codigo_correto_emite_sessao(ambiente):
    db, momento = ambiente

    token = verificar(db, momento)
    db.flush()

    assert isinstance(token, str)
    assert len(token) >= 43

    desafio = db.query(DesafioVerificacaoCliente).one()
    assert desafio.usado_em is not None

    assert db.query(SessaoVerificadaCliente).count() == 1

    assert servico.validar_sessao_verificada_cliente(
        db=db,
        tenant_slug=TENANT,
        telefone=TELEFONE,
        token=token,
        chave_secreta=CHAVE_TESTE,
        agora=momento,
    ) is True


def test_codigo_incorreto_nao_emite_sessao(ambiente):
    db, momento = ambiente

    token = verificar(db, momento, codigo="999999")
    db.flush()

    assert token is None

    desafio = db.query(DesafioVerificacaoCliente).one()
    assert desafio.tentativas == 1
    assert desafio.usado_em is None
    assert db.query(SessaoVerificadaCliente).count() == 0


def test_outro_tenant_nao_obtem_sessao(ambiente):
    db, momento = ambiente

    token = verificar(db, momento, tenant="tenant-b")
    db.flush()

    assert token is None
    assert db.query(SessaoVerificadaCliente).count() == 0

    desafio = db.query(DesafioVerificacaoCliente).one()
    assert desafio.tentativas == 0
    assert desafio.usado_em is None


def test_desafio_expirado_nao_emite_sessao(ambiente):
    db, momento = ambiente

    token = verificar(
        db,
        momento + timedelta(minutes=6),
    )
    db.flush()

    assert token is None
    assert db.query(SessaoVerificadaCliente).count() == 0


def test_limite_de_tentativas_impede_sessao(ambiente):
    db, momento = ambiente

    desafio = db.query(DesafioVerificacaoCliente).one()
    desafio.tentativas = 5
    desafio.bloqueado_em = momento
    db.flush()

    token = verificar(db, momento)
    db.flush()

    assert token is None
    assert db.query(SessaoVerificadaCliente).count() == 0


def test_desafio_consumido_nao_emite_nova_sessao(ambiente):
    db, momento = ambiente

    primeiro = verificar(db, momento)
    db.flush()

    segundo = verificar(db, momento)
    db.flush()

    assert isinstance(primeiro, str)
    assert segundo is None
    assert db.query(SessaoVerificadaCliente).count() == 1
