
from dataclasses import replace
from datetime import datetime, timezone
import time

import pytest

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from models import ContaClienteFinal

from services.conta_cliente_final_service import (
    criar_conta_cliente_final,
)
from services.login_cliente_final_service import (
    autenticar_cliente_final,
)

from cliente_final_consentimento_rascunho_585 import (
    ConsentimentoClienteFinalRascunho585 as Consentimento,
)
from cliente_final_marketing_catalogo_rascunho_606 import (
    preparar_texto_marketing,
)
from cliente_final_apresentacao_marketing_rascunho_607 import (
    apresentar_texto,
)
from cliente_final_uso_unico_rascunho_608 import (
    ComprovanteJaUtilizado608,
    usos_608,
)
from cliente_final_marketing_sessao_rascunho_626 import (
    autorizar_marketing_com_sessao_626,
)

from test_cliente_final_cadastro_transacional_592 import (
    engine,
)


SEGREDO = b"segredo-experimental-627-" + b"x" * 32
SENHA = "SenhaFicticia627!"
TEXTO = "Comunicacoes opcionais de teste 627."


@pytest.fixture
def ambiente_627(engine):
    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    with engine.begin() as conexao:
        Consentimento.__table__.create(
            bind=conexao,
            checkfirst=True,
        )
        usos_608.create(
            bind=conexao,
            checkfirst=True,
        )

    def criar(email):
        with Session(engine) as db:
            conta = criar_conta_cliente_final(
                db=db,
                nome="Cliente Integrado 627",
                email=email,
                senha=SENHA,
                telefone="81999997777",
            )
            conta_id = conta.id

        # Confirmacao simulada somente no banco isolado.
        with Session(engine) as db:
            with db.begin():
                conta = db.get(ContaClienteFinal, conta_id)
                assert conta is not None
                conta.email_confirmado_em = datetime.now(
                    timezone.utc
                ).replace(tzinfo=None)

        with Session(engine) as db:
            sessao = autenticar_cliente_final(
                db=db,
                email=email,
                senha=SENHA,
            )
            assert sessao["cliente_id"] == conta_id
            return conta_id, sessao["access_token"]

    documento = replace(
        preparar_texto_marketing(
            versao="marketing-627",
            conteudo=TEXTO,
        ),
        estado="publicado",
    )

    return engine, criar, documento


def apresentar(documento, conta_id, agora):
    resposta = apresentar_texto(
        documento=documento,
        conta_cliente_id=conta_id,
        segredo=SEGREDO,
        agora=agora,
    )
    assert resposta["texto"] == TEXTO
    return resposta["comprovante"]


def autorizar(
    engine,
    token,
    comprovante,
    documento,
    agora,
):
    with Session(engine) as db:
        with db.begin():
            return autorizar_marketing_com_sessao_626(
                db=db,
                token_sessao=token,
                autorizado=True,
                comprovante=comprovante,
                documento=documento,
                segredo=SEGREDO,
                agora=agora,
            )


def totais(engine, conta_id):
    with Session(engine) as db:
        consentimentos = db.scalar(
            select(func.count())
            .select_from(Consentimento)
            .where(
                Consentimento.conta_cliente_id == conta_id,
                Consentimento.tipo == "marketing_whatsapp",
            )
        )
        usos = db.scalar(
            select(func.count()).select_from(usos_608)
        )
        return consentimentos, usos


def test_627_login_real_apresentacao_e_autorizacao(
    ambiente_627,
):
    engine, criar, documento = ambiente_627
    conta_id, token = criar("cliente627a@example.com")
    agora = int(time.time())

    comprovante = apresentar(documento, conta_id, agora)
    autorizar(engine, token, comprovante, documento, agora)

    assert totais(engine, conta_id) == (1, 1)

    with Session(engine) as db:
        registro = db.scalar(
            select(Consentimento).where(
                Consentimento.conta_cliente_id == conta_id,
                Consentimento.tipo == "marketing_whatsapp",
            )
        )
        assert registro is not None
        assert registro.aceito is True


def test_627_comprovante_nao_pode_ser_reutilizado(
    ambiente_627,
):
    engine, criar, documento = ambiente_627
    conta_id, token = criar("cliente627b@example.com")
    agora = int(time.time())
    comprovante = apresentar(documento, conta_id, agora)

    autorizar(engine, token, comprovante, documento, agora)

    with pytest.raises(ComprovanteJaUtilizado608):
        autorizar(engine, token, comprovante, documento, agora)

    assert totais(engine, conta_id) == (1, 1)


def test_627_comprovante_de_outra_conta_rejeitado(
    ambiente_627,
):
    engine, criar, documento = ambiente_627

    conta_a, _ = criar("cliente627c1@example.com")
    conta_b, token_b = criar("cliente627c2@example.com")
    agora = int(time.time())

    comprovante = apresentar(documento, conta_a, agora)

    with pytest.raises(ValueError):
        autorizar(engine, token_b, comprovante, documento, agora)

    assert totais(engine, conta_a) == (0, 0)
    assert totais(engine, conta_b) == (0, 0)


def test_627_rollback_libera_comprovante(
    ambiente_627,
):
    engine, criar, documento = ambiente_627

    conta_id, token = criar("cliente627d@example.com")
    agora = int(time.time())
    comprovante = apresentar(documento, conta_id, agora)

    with pytest.raises(RuntimeError):
        with Session(engine) as db:
            with db.begin():
                autorizar_marketing_com_sessao_626(
                    db=db,
                    token_sessao=token,
                    autorizado=True,
                    comprovante=comprovante,
                    documento=documento,
                    segredo=SEGREDO,
                    agora=agora,
                )
                raise RuntimeError("Falha antes do commit")

    assert totais(engine, conta_id) == (0, 0)

    autorizar(engine, token, comprovante, documento, agora)
    assert totais(engine, conta_id) == (1, 1)
