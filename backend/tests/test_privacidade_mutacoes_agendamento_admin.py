from datetime import date, datetime, timedelta, UTC

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from routers import agendamento_router


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={
            "check_same_thread": False,
        },
        poolclass=StaticPool,
    )

    models.Agendamento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    db = Session()

    ana = models.Agendamento(
        codigo_publico="mut-a",
        barbearia_slug="tenant-a",
        cliente_nome="Cliente Ana",
        telefone_cliente="81911111111",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 10, 2),
        horario="09:00",
        valor=120,
        status="confirmado",
    )

    bruno = models.Agendamento(
        codigo_publico="mut-b",
        barbearia_slug="tenant-a",
        cliente_nome="Cliente Bruno",
        telefone_cliente="81922222222",
        servico="Barba",
        profissional="Bruno",
        data=date(2026, 10, 2),
        horario="10:00",
        valor=80,
        status="confirmado",
    )

    outro_tenant = models.Agendamento(
        codigo_publico="mut-outro",
        barbearia_slug="tenant-b",
        cliente_nome="Outro Tenant",
        telefone_cliente="81933333333",
        servico="Corte",
        profissional="Ana",
        data=date(2026, 10, 2),
        horario="11:00",
        valor=999,
        status="confirmado",
    )

    db.add_all(
        [
            ana,
            bruno,
            outro_tenant,
        ]
    )

    db.commit()

    db.refresh(ana)
    db.refresh(bruno)

    try:
        yield {
            "db": db,
            "ana": ana.id,
            "bruno": bruno.id,
        }
    finally:
        db.close()
        engine.dispose()


def contexto(
    papel="recepcao",
    permissoes=None,
    profissional_nome="",
):
    return {
        "papel": papel,
        "permissoes": permissoes or [],
        "profissional_nome":
            profissional_nome,
    }


def test_gestor_altera_status_e_recebe_valor(
    db_session,
):
    resposta = (
        agendamento_router
        .atualizar_status_agendamento_admin(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            dados=(
                agendamento_router
                .AtualizarStatusAgendamento(
                    status="faltou"
                )
            ),
            db=db_session["db"],
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                papel="gestor",
                permissoes=["*"],
            ),
        )
    )

    assert resposta["agendamento"]["status"] == "faltou"
    assert resposta["agendamento"]["valor"] == 120


def test_recepcao_marca_falta_sem_receber_valor(
    db_session,
):
    resposta = (
        agendamento_router
        .atualizar_status_agendamento_admin(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            dados=(
                agendamento_router
                .AtualizarStatusAgendamento(
                    status="faltou"
                )
            ),
            db=db_session["db"],
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                permissoes=[
                    "marcar_falta",
                ],
            ),
        )
    )

    assert resposta[
        "agendamento"
    ]["status"] == "faltou"

    assert resposta[
        "agendamento"
    ]["valor"] is None


def test_editar_agendamento_nao_pode_concluir(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .atualizar_status_agendamento_admin(
                tenant_slug="tenant-a",
                agendamento_id=db_session["ana"],
                dados=(
                    agendamento_router
                    .AtualizarStatusAgendamento(
                        status="concluido"
                    )
                ),
                db=db_session["db"],
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(
                    permissoes=[
                        "editar_agendamento",
                    ],
                ),
            )
        )

    assert erro.value.status_code == 403


def test_editar_agendamento_nao_pode_marcar_falta(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .atualizar_status_agendamento_admin(
                tenant_slug="tenant-a",
                agendamento_id=db_session["ana"],
                dados=(
                    agendamento_router
                    .AtualizarStatusAgendamento(
                        status="faltou"
                    )
                ),
                db=db_session["db"],
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(
                    permissoes=[
                        "editar_agendamento",
                    ],
                ),
            )
        )

    assert erro.value.status_code == 403


def test_concluir_agendamento_permite_conclusao(
    db_session,
    monkeypatch,
):
    monkeypatch.setattr(
        agendamento_router.comissao_service,
        "gerar_comissao_atendimento_se_necessario",
        lambda *_args, **_kwargs: None,
    )

    resposta = (
        agendamento_router
        .atualizar_status_agendamento_admin(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            dados=(
                agendamento_router
                .AtualizarStatusAgendamento(
                    status="concluido"
                )
            ),
            db=db_session["db"],
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                permissoes=[
                    "concluir_agendamento",
                ],
            ),
        )
    )

    assert (
        resposta["agendamento"]["status"]
        == "concluido"
    )

    assert (
        resposta["agendamento"]["valor"]
        is None
    )


def test_status_sem_permissao_recebe_403(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .atualizar_status_agendamento_admin(
                tenant_slug="tenant-a",
                agendamento_id=db_session["ana"],
                dados=(
                    agendamento_router
                    .AtualizarStatusAgendamento(
                        status="faltou"
                    )
                ),
                db=db_session["db"],
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(),
            )
        )

    assert erro.value.status_code == 403


def test_prestador_nao_altera_agendamento_alheio(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .atualizar_status_agendamento_admin(
                tenant_slug="tenant-a",
                agendamento_id=db_session["bruno"],
                dados=(
                    agendamento_router
                    .AtualizarStatusAgendamento(
                        status="faltou"
                    )
                ),
                db=db_session["db"],
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(
                    papel="prestador",
                    profissional_nome="Ana",
                    permissoes=[
                        "marcar_falta",
                    ],
                ),
            )
        )

    assert erro.value.status_code == 403


def test_prestador_altera_agendamento_proprio(
    db_session,
):
    resposta = (
        agendamento_router
        .atualizar_status_agendamento_admin(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            dados=(
                agendamento_router
                .AtualizarStatusAgendamento(
                    status="faltou"
                )
            ),
            db=db_session["db"],
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                papel="prestador",
                profissional_nome="Ana",
                permissoes=[
                    "marcar_falta",
                ],
            ),
        )
    )

    assert resposta[
        "agendamento"
    ]["status"] == "faltou"


def test_cancelamento_com_permissao_redige_valor(
    db_session,
):
    resposta = (
        agendamento_router
        .cancelar_agendamento_admin(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            dados=(
                agendamento_router
                .CancelarAgendamentoAdmin(
                    motivo_cancelamento=
                        "Cliente pediu"
                )
            ),
            db=db_session["db"],
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                permissoes=[
                    "cancelar_agendamento",
                ],
            ),
        )
    )

    assert resposta[
        "agendamento"
    ]["status"] == "cancelado"

    assert resposta[
        "agendamento"
    ]["valor"] is None


def test_cancelamento_sem_permissao_recebe_403(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .cancelar_agendamento_admin(
                tenant_slug="tenant-a",
                agendamento_id=db_session["ana"],
                dados=(
                    agendamento_router
                    .CancelarAgendamentoAdmin(
                        motivo_cancelamento="Teste"
                    )
                ),
                db=db_session["db"],
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(),
            )
        )

    assert erro.value.status_code == 403


def test_observacao_com_permissao_redige_valor(
    db_session,
):
    resposta = (
        agendamento_router
        .atualizar_observacao_interna_agendamento(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            dados=(
                agendamento_router
                .AtualizarObservacaoInternaAgendamento(
                    observacao_interna=
                        "Retornar ligacao"
                )
            ),
            db=db_session["db"],
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                permissoes=[
                    "editar_agendamento",
                ],
            ),
        )
    )

    assert (
        resposta[
            "agendamento"
        ]["observacao_interna"]
        == "Retornar ligacao"
    )

    assert resposta[
        "agendamento"
    ]["valor"] is None


def test_observacao_sem_permissao_recebe_403(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .atualizar_observacao_interna_agendamento(
                tenant_slug="tenant-a",
                agendamento_id=db_session["ana"],
                dados=(
                    agendamento_router
                    .AtualizarObservacaoInternaAgendamento(
                        observacao_interna="Teste"
                    )
                ),
                db=db_session["db"],
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(),
            )
        )

    assert erro.value.status_code == 403


def test_prestador_nao_cancela_agendamento_alheio(
    db_session,
):
    with pytest.raises(
        HTTPException
    ) as erro:
        (
            agendamento_router
            .cancelar_agendamento_admin(
                tenant_slug="tenant-a",
                agendamento_id=db_session["bruno"],
                dados=(
                    agendamento_router
                    .CancelarAgendamentoAdmin(
                        motivo_cancelamento="Teste"
                    )
                ),
                db=db_session["db"],
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(
                    papel="prestador",
                    profissional_nome="Ana",
                    permissoes=[
                        "cancelar_agendamento",
                    ],
                ),
            )
        )

    assert erro.value.status_code == 403


def test_status_admin_preserva_confirmacao_cliente(
    db_session,
):
    db = db_session["db"]

    momento_confirmacao = datetime(
        2026,
        10,
        7,
        18,
        30,
    )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == db_session["ana"]
        )
        .one()
    )

    agendamento.confirmado_cliente_em = (
        momento_confirmacao
    )
    agendamento.confirmacao_cliente_origem = (
        "publico"
    )

    db.commit()

    agendamento_router.atualizar_status_agendamento_admin(
        tenant_slug="tenant-a",
        agendamento_id=db_session["ana"],
        dados=(
            agendamento_router
            .AtualizarStatusAgendamento(
                status="faltou"
            )
        ),
        db=db,
        _tenant_autorizado="tenant-a",
        contexto_usuario=contexto(
            papel="gestor",
            permissoes=["*"],
        ),
    )

    db.expire_all()

    atualizado = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == db_session["ana"]
        )
        .one()
    )

    assert (
        atualizado.confirmado_cliente_em
        == momento_confirmacao
    )

    assert (
        atualizado.confirmacao_cliente_origem
        == "publico"
    )


def test_observacao_admin_preserva_confirmacao_cliente(
    db_session,
):
    db = db_session["db"]

    momento_confirmacao = datetime(
        2026,
        10,
        7,
        18,
        45,
    )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == db_session["ana"]
        )
        .one()
    )

    agendamento.confirmado_cliente_em = (
        momento_confirmacao
    )
    agendamento.confirmacao_cliente_origem = (
        "publico"
    )

    db.commit()

    agendamento_router.atualizar_observacao_interna_agendamento(
        tenant_slug="tenant-a",
        agendamento_id=db_session["ana"],
        dados=(
            agendamento_router
            .AtualizarObservacaoInternaAgendamento(
                observacao_interna=(
                    "Cliente prefere atendimento rapido"
                )
            )
        ),
        db=db,
        _tenant_autorizado="tenant-a",
        contexto_usuario=contexto(
            papel="gestor",
            permissoes=[
                "editar_agendamento"
            ],
        ),
    )

    db.expire_all()

    atualizado = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == db_session["ana"]
        )
        .one()
    )

    assert (
        atualizado.confirmado_cliente_em
        == momento_confirmacao
    )

    assert (
        atualizado.confirmacao_cliente_origem
        == "publico"
    )


def test_solicitacao_confirmacao_admin_aplica_cooldown(
    db_session,
):
    db = db_session["db"]

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == db_session["ana"]
        )
        .one()
    )

    agendamento.status = "confirmado"
    agendamento.confirmado_cliente_em = None
    agendamento.confirmacao_solicitada_em = None

    db.commit()

    primeira = (
        agendamento_router
        .registrar_solicitacao_confirmacao_admin(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            db=db,
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                papel="gestor",
                permissoes=["editar_agendamento"],
            ),
        )
    )

    primeiro_timestamp = (
        primeira["agendamento"][
            "confirmacao_solicitada_em"
        ]
    )

    assert primeiro_timestamp

    with pytest.raises(HTTPException) as erro:
        (
            agendamento_router
            .registrar_solicitacao_confirmacao_admin(
                tenant_slug="tenant-a",
                agendamento_id=db_session["ana"],
                db=db,
                _tenant_autorizado="tenant-a",
                contexto_usuario=contexto(
                    papel="gestor",
                    permissoes=["editar_agendamento"],
                ),
            )
        )

    assert erro.value.status_code == 409
    assert "Aguarde" in erro.value.detail

    registro = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == db_session["ana"]
        )
        .one()
    )

    registro.confirmacao_solicitada_em = (
        datetime.now(UTC).replace(
            tzinfo=None
        )
        - timedelta(minutes=20)
    )

    db.commit()

    anterior = registro.confirmacao_solicitada_em

    terceira = (
        agendamento_router
        .registrar_solicitacao_confirmacao_admin(
            tenant_slug="tenant-a",
            agendamento_id=db_session["ana"],
            db=db,
            _tenant_autorizado="tenant-a",
            contexto_usuario=contexto(
                papel="gestor",
                permissoes=["editar_agendamento"],
            ),
        )
    )

    novo_timestamp = (
        datetime.fromisoformat(
            terceira["agendamento"][
                "confirmacao_solicitada_em"
            ]
        )
    )

    assert novo_timestamp > anterior
