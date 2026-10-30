from datetime import date

import pytest

from fastapi.testclient import TestClient

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models

from main import app
from routers import agendamento_router


@pytest.fixture()
def ambiente_avaliacao_http():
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

    models.ConfiguracaoAgenda.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.AvaliacaoAtendimento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    Session = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    def override_get_db():
        db = Session()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[
        agendamento_router.get_db
    ] = override_get_db

    db = Session()

    try:
        concluido = models.Agendamento(
            id=5001,
            codigo_publico="publico-concluido",
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Concluido",
            telefone_cliente="81999999999",
            servico="Corte",
            profissional="Ana",
            data=date(2026, 10, 6),
            horario="10:00",
            valor=50,
            status="concluido",
        )

        confirmado = models.Agendamento(
            id=5002,
            codigo_publico="publico-confirmado",
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Confirmado",
            telefone_cliente="81888888888",
            servico="Barba",
            profissional="Bruno",
            data=date(2026, 10, 6),
            horario="11:00",
            valor=40,
            status="confirmado",
        )

        outro_tenant = models.Agendamento(
            id=5003,
            codigo_publico="publico-outro-tenant",
            barbearia_slug="tenant-b",
            cliente_nome="Outro Tenant",
            telefone_cliente="81777777777",
            servico="Corte",
            profissional="Carlos",
            data=date(2026, 10, 6),
            horario="12:00",
            valor=60,
            status="concluido",
        )

        db.add_all([
            concluido,
            confirmado,
            outro_tenant,
        ])

        db.commit()

    finally:
        db.close()

    client = TestClient(app)

    try:
        yield {
            "client": client,
            "Session": Session,
        }
    finally:
        app.dependency_overrides.pop(
            agendamento_router.get_db,
            None,
        )

        engine.dispose()


def url(
    codigo="publico-concluido",
    tenant="tenant-a",
):
    return (
        f"/api/{tenant}/agendamentos/publico/"
        f"{codigo}/avaliacao"
    )


def payload(
    telefone="(81) 99999-9999",
    nota=5,
    comentario="Atendimento excelente.",
):
    return {
        "telefone_cliente": telefone,
        "nota": nota,
        "comentario": comentario,
    }


def test_cliente_avalia_atendimento_concluido(
    ambiente_avaliacao_http,
):
    client = ambiente_avaliacao_http["client"]
    Session = ambiente_avaliacao_http["Session"]

    resposta = client.post(
        url(),
        json=payload(),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["avaliacao"]["agendamento_id"] == 5001
    assert dados["avaliacao"]["nota"] == 5
    assert (
        dados["avaliacao"]["comentario"]
        == "Atendimento excelente."
    )

    db = Session()

    try:
        avaliacao = (
            db.query(models.AvaliacaoAtendimento)
            .filter(
                models.AvaliacaoAtendimento.agendamento_id
                == 5001
            )
            .one()
        )

        assert avaliacao.barbearia_slug == "tenant-a"
        assert avaliacao.nota == 5

    finally:
        db.close()


def test_telefone_incorreto_nao_identifica_agendamento(
    ambiente_avaliacao_http,
):
    client = ambiente_avaliacao_http["client"]

    resposta = client.post(
        url(),
        json=payload(
            telefone="81911111111",
        ),
    )

    assert resposta.status_code == 404


def test_nao_avalia_agendamento_nao_concluido(
    ambiente_avaliacao_http,
):
    client = ambiente_avaliacao_http["client"]

    resposta = client.post(
        url(
            codigo="publico-confirmado",
        ),
        json=payload(
            telefone="81888888888",
        ),
    )

    assert resposta.status_code == 403


def test_nao_permite_avaliacao_duplicada(
    ambiente_avaliacao_http,
):
    client = ambiente_avaliacao_http["client"]

    primeira = client.post(
        url(),
        json=payload(),
    )

    assert primeira.status_code == 200

    segunda = client.post(
        url(),
        json=payload(
            nota=4,
            comentario="Segunda tentativa.",
        ),
    )

    assert segunda.status_code == 409


@pytest.mark.parametrize(
    "nota",
    [
        0,
        6,
    ],
)
def test_rejeita_nota_fora_da_faixa(
    ambiente_avaliacao_http,
    nota,
):
    client = ambiente_avaliacao_http["client"]

    resposta = client.post(
        url(),
        json=payload(
            nota=nota,
        ),
    )

    assert resposta.status_code == 422


def test_comentario_em_branco_vira_none(
    ambiente_avaliacao_http,
):
    client = ambiente_avaliacao_http["client"]

    resposta = client.post(
        url(),
        json=payload(
            comentario="   ",
        ),
    )

    assert resposta.status_code == 200
    assert resposta.json()["avaliacao"]["comentario"] is None


def test_tenant_incorreto_nao_acessa_agendamento(
    ambiente_avaliacao_http,
):
    client = ambiente_avaliacao_http["client"]

    resposta = client.post(
        url(
            codigo="publico-outro-tenant",
            tenant="tenant-a",
        ),
        json=payload(
            telefone="81777777777",
        ),
    )

    assert resposta.status_code == 404


def test_listagem_publica_indica_avaliacao_pendente(
    ambiente_avaliacao_http,
    monkeypatch,
):
    client = ambiente_avaliacao_http["client"]

    token = _criar_token_avaliacao_http_teste(
        ambiente=ambiente_avaliacao_http,
        monkeypatch=monkeypatch,
    )

    resposta = client.get(
        "/api/tenant-a/agendamentos/publico",
        params={
            "telefone": "81999999999",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200

    agendamento = resposta.json()["agendamentos"][0]

    assert agendamento["status"] == "concluido"
    assert agendamento["pode_avaliar"] is True
    assert agendamento["avaliacao"] is None


def test_listagem_publica_exibe_avaliacao_realizada(
    ambiente_avaliacao_http,
    monkeypatch,
):
    client = ambiente_avaliacao_http["client"]

    criada = client.post(
        url(),
        json=payload(
            nota=4,
            comentario="Muito bom.",
        ),
    )

    assert criada.status_code == 200

    token = _criar_token_avaliacao_http_teste(
        ambiente=ambiente_avaliacao_http,
        monkeypatch=monkeypatch,
    )

    resposta = client.get(
        "/api/tenant-a/agendamentos/publico",
        params={
            "telefone": "81999999999",
        },
        headers={"Authorization": f"Bearer {token}"},
    )

    assert resposta.status_code == 200

    agendamento = resposta.json()["agendamentos"][0]

    assert agendamento["pode_avaliar"] is False
    assert agendamento["avaliacao"]["nota"] == 4

    assert (
        agendamento["avaliacao"]["comentario"]
        == "Muito bom."
    )


def test_rejeita_comentario_acima_do_limite(
    ambiente_avaliacao_http,
):
    client = ambiente_avaliacao_http["client"]

    resposta = client.post(
        url(),
        json=payload(
            comentario="x" * 1001,
        ),
    )

    assert resposta.status_code == 422



def _criar_token_avaliacao_http_teste(
    *,
    ambiente,
    monkeypatch,
):
    """Cria sessao ficticia somente no SQLite em memoria."""
    from datetime import UTC, datetime, timedelta

    from settings import get_settings
    from services.cliente_verificacao_service import (
        calcular_hash_sessao_cliente,
        gerar_token_sessao_cliente,
    )

    chave = "segredo-exclusivo-testes-avaliacao-otp"
    tenant = "tenant-a"
    telefone = agendamento_router.normalizar_telefone_cliente(
        "81999999999"
    )

    assert telefone

    monkeypatch.setattr(
        get_settings(),
        "cliente_otp_secret_key",
        chave,
    )

    Session = ambiente["Session"]

    models.SessaoVerificadaCliente.__table__.create(
        bind=Session.kw["bind"],
        checkfirst=True,
    )

    token = gerar_token_sessao_cliente()
    agora = datetime.now(UTC).replace(tzinfo=None)

    with Session() as db:
        db.add(
            models.SessaoVerificadaCliente(
                barbearia_slug=tenant,
                telefone_cliente=telefone,
                token_hash=calcular_hash_sessao_cliente(
                    token=token,
                    tenant_slug=tenant,
                    chave_secreta=chave,
                ),
                criado_em=agora,
                expira_em=agora + timedelta(minutes=30),
            )
        )
        db.commit()

    return token
