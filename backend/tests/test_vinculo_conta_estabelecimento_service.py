"""Testes isolados do vinculo conta-estabelecimento."""

from datetime import date, datetime, timezone

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from models import (
    Agendamento,
    Barbearia,
    ContaClienteFinal,
    VinculoContaAgendamento,
    VinculoContaEstabelecimento,
)
from security import gerar_hash_senha
from services.login_cliente_final_service import (
    autenticar_cliente_final,
)
from services.vinculo_conta_estabelecimento_service import (
    VinculoEstabelecimentoNaoAutorizado,
    criar_vinculo_pendente_por_agendamento,
)


SENHA = "SenhaSegura2026!"


def agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)


@pytest.fixture
def db():
    engine = create_engine("sqlite://")

    @event.listens_for(engine, "connect")
    def ativar_foreign_keys(conexao, _):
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
        Barbearia.__table__,
        Agendamento.__table__,
        VinculoContaAgendamento.__table__,
        VinculoContaEstabelecimento.__table__,
    ):
        tabela.create(bind=engine)

    try:
        with Session(engine) as sessao:
            momento = agora()

            for nome, email in (
                ("Cliente A", "a@example.com"),
                ("Cliente B", "b@example.com"),
            ):
                sessao.add(
                    ContaClienteFinal(
                        nome=nome,
                        email=email,
                        senha_hash=gerar_hash_senha(SENHA),
                        ativo=True,
                        email_confirmado_em=momento,
                        criado_em=momento,
                        atualizado_em=momento,
                    )
                )

            for nome, slug in (
                ("Salao A", "salao-a"),
                ("Barbearia B", "barbearia-b"),
            ):
                sessao.add(
                    Barbearia(
                        nome=nome,
                        slug=slug,
                    )
                )

            for tenant, codigo, dia in (
                ("salao-a", "RESERVA-A1", 10),
                ("salao-a", "RESERVA-A2", 11),
                ("salao-a", "RESERVA-A3", 12),
                ("barbearia-b", "RESERVA-B1", 13),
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

            contas = {
                conta.email: conta
                for conta in sessao.query(ContaClienteFinal).all()
            }

            reservas = {
                reserva.codigo_publico: reserva
                for reserva in sessao.query(Agendamento).all()
            }

            # Cada comprovacao pertence a uma conta especifica.
            for email, codigo in (
                ("a@example.com", "RESERVA-A1"),
                ("a@example.com", "RESERVA-B1"),
                ("b@example.com", "RESERVA-A2"),
            ):
                sessao.add(
                    VinculoContaAgendamento(
                        conta_cliente_id=contas[email].id,
                        agendamento_id=reservas[codigo].id,
                        origem_comprovacao="credencial_individual",
                        vinculado_em=momento,
                    )
                )

            sessao.commit()
            yield sessao

    finally:
        engine.dispose()


def sessao_cliente(db, email="a@example.com"):
    return autenticar_cliente_final(
        db=db,
        email=email,
        senha=SENHA,
    )["access_token"]


def reserva_id(db, codigo):
    return (
        db.query(Agendamento)
        .filter(Agendamento.codigo_publico == codigo)
        .one()
        .id
    )


def criar_pendente(
    db,
    *,
    email="a@example.com",
    tenant="salao-a",
    codigo="RESERVA-A1",
):
    return criar_vinculo_pendente_por_agendamento(
        db=db,
        token_sessao=sessao_cliente(db, email),
        tenant_slug=tenant,
        agendamento_id=reserva_id(db, codigo),
    )


def quantidade(db):
    return db.query(VinculoContaEstabelecimento).count()


def test_cria_vinculo_inativo_com_agendamento_comprovado(db):
    resultado = criar_pendente(db)

    assert resultado["criado"] is True
    assert resultado["ativo"] is False
    assert quantidade(db) == 1

    vinculo = db.query(VinculoContaEstabelecimento).one()

    assert vinculo.ativo is False
    assert vinculo.ativado_em is None
    assert vinculo.origem_comprovacao == "agendamento_comprovado"

    conta = db.query(ContaClienteFinal).filter_by(
        email="a@example.com"
    ).one()
    empresa = db.query(Barbearia).filter_by(slug="salao-a").one()

    assert vinculo.conta_cliente_id == conta.id
    assert vinculo.barbearia_id == empresa.id


def test_outra_conta_nao_assume_agendamento(db):
    with pytest.raises(VinculoEstabelecimentoNaoAutorizado):
        criar_pendente(
            db,
            email="b@example.com",
            codigo="RESERVA-A1",
        )

    assert quantidade(db) == 0


def test_agendamento_de_outro_tenant_rejeitado(db):
    with pytest.raises(VinculoEstabelecimentoNaoAutorizado):
        criar_pendente(
            db,
            tenant="barbearia-b",
            codigo="RESERVA-A1",
        )

    assert quantidade(db) == 0


def test_agendamento_sem_comprovacao_rejeitado(db):
    with pytest.raises(VinculoEstabelecimentoNaoAutorizado):
        criar_pendente(db, codigo="RESERVA-A3")

    assert quantidade(db) == 0


def test_repeticao_nao_duplica_vinculo(db):
    primeiro = criar_pendente(db)
    segundo = criar_pendente(db)

    assert primeiro["criado"] is True
    assert segundo["criado"] is False
    assert primeiro["vinculo_id"] == segundo["vinculo_id"]
    assert segundo["ativo"] is False
    assert quantidade(db) == 1


def test_vinculo_inativo_nao_reativa(db):
    criar_pendente(db)

    anterior = db.query(VinculoContaEstabelecimento).one()
    id_anterior = anterior.id

    resultado = criar_pendente(db)

    db.expire_all()
    atual = db.query(VinculoContaEstabelecimento).one()

    assert resultado["criado"] is False
    assert resultado["ativo"] is False
    assert atual.id == id_anterior
    assert atual.ativo is False
    assert atual.ativado_em is None


def test_mesma_conta_em_dois_estabelecimentos(db):
    primeiro = criar_pendente(db)

    segundo = criar_pendente(
        db,
        tenant="barbearia-b",
        codigo="RESERVA-B1",
    )

    assert primeiro["criado"] is True
    assert segundo["criado"] is True
    assert quantidade(db) == 2

    vinculos = db.query(VinculoContaEstabelecimento).all()

    assert len({v.barbearia_id for v in vinculos}) == 2
    assert len({v.conta_cliente_id for v in vinculos}) == 1
    assert all(v.ativo is False for v in vinculos)


def test_vinculo_nao_modifica_agendamento_comprovado(db):
    antes = [
        (
            v.conta_cliente_id,
            v.agendamento_id,
            v.origem_comprovacao,
            v.vinculado_em,
        )
        for v in db.query(VinculoContaAgendamento)
        .order_by(VinculoContaAgendamento.id)
    ]

    criar_pendente(db)

    depois = [
        (
            v.conta_cliente_id,
            v.agendamento_id,
            v.origem_comprovacao,
            v.vinculado_em,
        )
        for v in db.query(VinculoContaAgendamento)
        .order_by(VinculoContaAgendamento.id)
    ]

    assert depois == antes
    assert quantidade(db) == 1


def test_tenant_inexistente_rejeitado(db):
    with pytest.raises(VinculoEstabelecimentoNaoAutorizado):
        criar_pendente(db, tenant="estabelecimento-inexistente")

    assert quantidade(db) == 0


def test_id_de_agendamento_invalido_rejeitado(db):
    token = sessao_cliente(db)

    for identificador in (0, -1, True, "1"):
        with pytest.raises(VinculoEstabelecimentoNaoAutorizado):
            criar_vinculo_pendente_por_agendamento(
                db=db,
                token_sessao=token,
                tenant_slug="salao-a",
                agendamento_id=identificador,
            )

    assert quantidade(db) == 0
