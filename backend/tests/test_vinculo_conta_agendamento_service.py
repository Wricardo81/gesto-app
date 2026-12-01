"""Testes de autorizacao e isolamento de reservas."""

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    Agendamento,
    VinculoContaAgendamento,
)
from security import gerar_hash_senha
from services.login_cliente_final_service import (
    autenticar_cliente_final,
)
from services.acesso_individual_cliente_service import (
    gerar_credencial_acesso_individual,
)
from services.vinculo_conta_agendamento_service import (
    VinculoNaoAutorizado,
    vincular_agendamento_a_conta,
)


CHAVE = "segredo-exclusivo-dos-testes-de-vinculo"
OUTRA_CHAVE = (
    "chave-alternativa-de-testes-com-mais-de-trinta-e-dois-caracteres"
)
SENHA = "SenhaSegura2026!"


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def ativar_fks(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as conexao:
        conexao.exec_driver_sql(
            "CREATE TABLE profissionais (id INTEGER PRIMARY KEY)"
        )
        conexao.exec_driver_sql(
            "CREATE TABLE servicos (id INTEGER PRIMARY KEY)"
        )

    for tabela in (
        ContaClienteFinal.__table__,
        Agendamento.__table__,
        VinculoContaAgendamento.__table__,
    ):
        tabela.create(bind=engine)

    try:
        with Session(engine) as sessao:
            momento = datetime.now(timezone.utc).replace(
                tzinfo=None
            )

            for nome, email in (
                ("Cliente A", "a@example.com"),
                ("Cliente B", "b@example.com"),
            ):
                sessao.add(
                    ContaClienteFinal(
                        nome=nome,
                        email=email,
                        senha_hash=gerar_hash_senha(SENHA),
                        email_confirmado_em=momento,
                        ativo=True,
                        criado_em=momento,
                        atualizado_em=momento,
                    )
                )

            for tenant, codigo, dia in (
                ("salao-a", "RESERVA-A", 10),
                ("barbearia-b", "RESERVA-B", 11),
            ):
                sessao.add(
                    Agendamento(
                        barbearia_slug=tenant,
                        codigo_publico=codigo,
                        cliente_nome="Cliente Teste",
                        telefone_cliente="81999999999",
                        servico="Corte",
                        data=date(2026, 12, dia),
                        horario="14:00",
                        status="confirmado",
                    )
                )

            sessao.commit()
            yield sessao
    finally:
        engine.dispose()


def criar_sessao(db, email="a@example.com"):
    return autenticar_cliente_final(
        db=db,
        email=email,
        senha=SENHA,
    )["access_token"]


def criar_prova(
    tenant="salao-a",
    codigo="RESERVA-A",
    chave=CHAVE,
    **extras,
):
    return gerar_credencial_acesso_individual(
        tenant_slug=tenant,
        codigo_publico=codigo,
        chave_secreta=chave,
        **extras,
    )


def vincular(
    db,
    *,
    email="a@example.com",
    tenant="salao-a",
    codigo="RESERVA-A",
    credencial=None,
    token_sessao=None,
):
    return vincular_agendamento_a_conta(
        db=db,
        token_sessao=(
            token_sessao if token_sessao is not None
            else criar_sessao(db, email)
        ),
        tenant_slug=tenant,
        codigo_publico=codigo,
        credencial_individual=(
            credencial if credencial is not None
            else criar_prova(tenant, codigo)
        ),
        chave_secreta=CHAVE,
    )


def quantidade(db):
    return db.query(VinculoContaAgendamento).count()


def test_vinculacao_valida(db):
    assert vincular(db)["vinculado"] is True
    assert quantidade(db) == 1


def test_credencial_falsa_rejeitada(db):
    with pytest.raises(VinculoNaoAutorizado):
        vincular(db, credencial="credencial-falsa")
    assert quantidade(db) == 0


def test_credencial_de_outro_tenant_rejeitada(db):
    with pytest.raises(VinculoNaoAutorizado):
        vincular(
            db,
            credencial=criar_prova(
                "barbearia-b", "RESERVA-B"
            ),
        )
    assert quantidade(db) == 0


def test_credencial_de_outra_reserva_rejeitada(db):
    with pytest.raises(VinculoNaoAutorizado):
        vincular(
            db,
            credencial=criar_prova(
                "salao-a", "OUTRA-RESERVA"
            ),
        )
    assert quantidade(db) == 0


def test_credencial_expirada_rejeitada(db):
    with pytest.raises(VinculoNaoAutorizado):
        vincular(
            db,
            credencial=criar_prova(
                agora=1000000000,
                validade_segundos=900,
            ),
        )
    assert quantidade(db) == 0


def test_reserva_inexistente_rejeitada(db):
    with pytest.raises(VinculoNaoAutorizado):
        vincular(
            db,
            codigo="RESERVA-INEXISTENTE",
        )
    assert quantidade(db) == 0


def test_outra_conta_nao_assume_reserva(db):
    vincular(db, email="a@example.com")

    with pytest.raises(VinculoNaoAutorizado):
        vincular(db, email="b@example.com")

    assert quantidade(db) == 1


def test_repeticao_da_credencial_rejeitada(db):
    credencial = criar_prova()
    vincular(db, credencial=credencial)

    with pytest.raises(VinculoNaoAutorizado):
        vincular(db, credencial=credencial)

    assert quantidade(db) == 1


def test_sessao_malformada_rejeitada(db):
    with pytest.raises(VinculoNaoAutorizado):
        vincular(db, token_sessao="jwt-invalido")
    assert quantidade(db) == 0


def test_conta_pode_vincular_dois_tenants(db):
    vincular(db, tenant="salao-a", codigo="RESERVA-A")
    vincular(
        db,
        tenant="barbearia-b",
        codigo="RESERVA-B",
    )
    assert quantidade(db) == 2


def test_token_assinado_com_outra_chave_rejeitado(db):
    assert len(OUTRA_CHAVE.encode("utf-8")) >= 32
    assert OUTRA_CHAVE != CHAVE

    credencial = criar_prova(chave=OUTRA_CHAVE)

    with pytest.raises(VinculoNaoAutorizado):
        vincular(db, credencial=credencial)

    assert quantidade(db) == 0
