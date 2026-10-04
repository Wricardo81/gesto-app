from datetime import date

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from services import servico_service


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    models.Base.metadata.create_all(engine)

    Sessao = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )

    db = Sessao()

    try:
        yield db
    finally:
        db.close()
        models.Base.metadata.drop_all(engine)


def criar_servico(
    db,
    tenant="tenant-a",
    nome="Corte",
    preco=50,
    duracao=30,
):
    servico = models.ServicoBarbearia(
        barbearia_slug=tenant,
        nome=nome,
        preco=preco,
        duracao=duracao,
    )

    db.add(servico)
    db.commit()
    db.refresh(servico)

    return servico


def criar_agendamento_confirmado(
    db,
    tenant="tenant-a",
    servico="Corte",
    servico_id=None,
):
    agendamento = models.Agendamento(
        codigo_publico="teste-servico-confirmado",
        barbearia_slug=tenant,
        cliente_nome="Cliente Teste",
        telefone_cliente="81999999999",
        servico=servico,
        servico_id=servico_id,
        profissional="Ana",
        data=date(2026, 10, 10),
        horario="10:00",
        valor=50,
        status="confirmado",
    )

    db.add(agendamento)
    db.commit()
    db.refresh(agendamento)

    return agendamento


def test_edita_servico_sem_agendamento_confirmado(
    db_session,
):
    servico = criar_servico(db_session)

    resposta = servico_service.atualizar_servico(
        db_session,
        "tenant-a",
        servico.id,
        servico_service.AtualizarServico(
            nome="Corte Premium",
            preco=70,
            duracao=45,
        ),
    )

    assert resposta["nome"] == "Corte Premium"
    assert resposta["preco"] == 70
    assert resposta["duracao"] == 45


def test_edicao_respeita_tenant(
    db_session,
):
    servico = criar_servico(
        db_session,
        tenant="tenant-a",
    )

    with pytest.raises(HTTPException) as erro:
        servico_service.atualizar_servico(
            db_session,
            "tenant-b",
            servico.id,
            servico_service.AtualizarServico(
                nome="Outro",
                preco=60,
                duracao=30,
            ),
        )

    assert erro.value.status_code == 404


def test_confirmado_permite_alterar_apenas_preco(
    db_session,
):
    servico = criar_servico(db_session)
    criar_agendamento_confirmado(
        db_session,
        servico_id=servico.id,
    )

    resposta = servico_service.atualizar_servico(
        db_session,
        "tenant-a",
        servico.id,
        servico_service.AtualizarServico(
            nome="Corte",
            preco=65,
            duracao=30,
        ),
    )

    assert resposta["preco"] == 65


def test_confirmado_bloqueia_nome_ou_duracao(
    db_session,
):
    servico = criar_servico(db_session)
    criar_agendamento_confirmado(
        db_session,
        servico_id=servico.id,
    )

    with pytest.raises(HTTPException) as erro:
        servico_service.atualizar_servico(
            db_session,
            "tenant-a",
            servico.id,
            servico_service.AtualizarServico(
                nome="Corte Novo",
                preco=50,
                duracao=45,
            ),
        )

    assert erro.value.status_code == 409


def test_exclusao_bloqueada_com_confirmado(
    db_session,
):
    servico = criar_servico(db_session)
    criar_agendamento_confirmado(
        db_session,
        servico_id=servico.id,
    )

    with pytest.raises(HTTPException) as erro:
        servico_service.deletar_servico(
            db_session,
            servico.id,
            "tenant-a",
        )

    assert erro.value.status_code == 409

    existente = (
        db_session.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.id
            == servico.id
        )
        .first()
    )

    assert existente is not None


def test_exclusao_remove_vinculos_profissionais(
    db_session,
):
    servico = criar_servico(db_session)

    profissional = models.Profissional(
        barbearia_slug="tenant-a",
        nome="Ana",
    )

    db_session.add(profissional)
    db_session.commit()
    db_session.refresh(profissional)

    vinculo = models.ServicoProfissional(
        barbearia_slug="tenant-a",
        servico_id=servico.id,
        profissional_id=profissional.id,
    )

    db_session.add(vinculo)
    db_session.commit()

    resposta = servico_service.deletar_servico(
        db_session,
        servico.id,
        "tenant-a",
    )

    assert resposta["id"] == servico.id

    total_vinculos = (
        db_session.query(models.ServicoProfissional)
        .filter(
            models.ServicoProfissional.servico_id
            == servico.id
        )
        .count()
    )

    assert total_vinculos == 0

    existente = (
        db_session.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.id
            == servico.id
        )
        .first()
    )

    assert existente is None



def test_servico_id_existe_no_metadata_orm():
    coluna = models.Agendamento.__table__.c.servico_id

    assert coluna.nullable is True

    destinos = {
        str(fk.column)
        for fk in coluna.foreign_keys
    }

    assert "servicos.id" in destinos


def test_servico_mesmo_nome_nao_herda_agendamento_de_outro_id(
    db_session,
):
    servico_original = criar_servico(
        db_session,
        nome="Servico Reutilizado",
    )

    servico_novo = criar_servico(
        db_session,
        nome="Servico Reutilizado",
    )

    criar_agendamento_confirmado(
        db_session,
        servico="Servico Reutilizado",
        servico_id=servico_original.id,
    )

    resposta = servico_service.deletar_servico(
        db_session,
        servico_novo.id,
        "tenant-a",
    )

    assert resposta["id"] == servico_novo.id


def test_agendamento_legacy_sem_servico_id_nao_bloqueia_servico_novo(
    db_session,
):
    servico_novo = criar_servico(
        db_session,
        nome="Nome Historico",
    )

    criar_agendamento_confirmado(
        db_session,
        servico="Nome Historico",
        servico_id=None,
    )

    resposta = servico_service.deletar_servico(
        db_session,
        servico_novo.id,
        "tenant-a",
    )

    assert resposta["id"] == servico_novo.id
