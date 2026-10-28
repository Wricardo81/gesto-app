from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from main import app
from routers import comissao_router
from security import criar_token_acesso


@pytest.fixture()
def ambiente_http(monkeypatch):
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

    models.ComissaoAtendimento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.RepasseProfissional.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.Barbearia.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.UsuarioOperacional.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    TestSession = sessionmaker(
        bind=engine,
        autocommit=False,
        autoflush=False,
    )

    # A seguranca importa SessaoLocal dentro da funcao.
    # O monkeypatch garante que ela use este SQLite isolado.
    monkeypatch.setattr(
        "database.SessaoLocal",
        TestSession,
    )

    import json

    with TestSession() as db:
        db.add(
            models.Barbearia(
                slug="tenant-teste",
                nome="Empresa HTTP Teste",
                email="gestor@teste.com",
                senha_hash="hash-ficticio",
                plano_codigo="profissional",
                plano_ativo=True,
            )
        )

        for identificador, papel, permissoes in (
            (
                1,
                "recepcao",
                [
                    "ver_dashboard",
                    "ver_agenda_geral",
                    "ver_fila_espera",
                    "gerenciar_fila_espera",
                ],
            ),
            (
                2,
                "prestador",
                [
                    "ver_agenda_propria",
                    "concluir_agendamento",
                    "ver_financeiro_proprio",
                    "ver_comissao_propria",
                ],
            ),
        ):
            db.add(
                models.UsuarioOperacional(
                    id=identificador,
                    barbearia_slug="tenant-teste",
                    nome=f"{papel.title()} Teste",
                    email=f"{papel}@teste.com",
                    senha_hash="hash-ficticio",
                    papel=papel,
                    permissoes_json=json.dumps(permissoes),
                    ativo=True,
                )
            )

        db.commit()

    def override_get_db():
        db = TestSession()

        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[
        comissao_router.get_db
    ] = override_get_db

    cliente = TestClient(app)

    try:
        yield {
            "client": cliente,
            "Session": TestSession,
        }
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def cabecalho_tenant(
    tenant_slug: str = "tenant-teste",
    papel: str = "gestor",
) -> dict:
    permissoes_por_papel = {
        "gestor": ["*"],
        "recepcao": [
            "ver_dashboard",
            "ver_agenda_geral",
            "ver_fila_espera",
            "gerenciar_fila_espera",
        ],
        "prestador": [
            "ver_agenda_propria",
            "concluir_agendamento",
            "ver_financeiro_proprio",
            "ver_comissao_propria",
        ],
    }

    token = criar_token_acesso(
        {
            "sub": tenant_slug,
            "tenant_slug": tenant_slug,
            "email": f"{papel}@teste.com",
            "role": "tenant_admin",
            "tipo_conta": (
                "tenant_admin"
                if papel == "gestor"
                else "usuario_operacional"
            ),
            **(
                {}
                if papel == "gestor"
                else {
                    "usuario_operacional_id": {
                        "recepcao": 1,
                        "prestador": 2,
                    }[papel]
                }
            ),
            "papel": papel,
            "perfil_operacional": papel,
            "papel_operacional": papel,
            "permissoes": permissoes_por_papel.get(
                papel,
                [],
            ),
            "nome": f"{papel.title()} Teste",
        }
    )

    return {
        "Authorization": f"Bearer {token}"
    }


def criar_comissao_pendente(Session):
    db = Session()

    try:
        agendamento = models.Agendamento(
            id=2001,
            barbearia_slug="tenant-teste",
            cliente_nome="Cliente HTTP",
            servico="Software",
            horario="10:00",
            data=date(2026, 9, 22),
            valor=1000.0,
            profissional="Ricardo",
            status="concluido",
        )

        comissao = models.ComissaoAtendimento(
            id=3001,
            barbearia_slug="tenant-teste",
            agendamento_id=2001,
            profissional_nome="Ricardo",
            servico="Software",
            valor_atendimento=1000.0,
            comissao_tipo="percentual",
            comissao_regra_valor=40.0,
            valor_comissao=400.0,
            status="pendente",
        )

        db.add(agendamento)
        db.add(comissao)
        db.commit()

    finally:
        db.close()


def test_rota_financeira_exige_autenticacao(
    ambiente_http,
):
    client = ambiente_http["client"]

    resposta = client.get(
        "/api/tenant-teste/comissoes/pendentes"
    )

    assert resposta.status_code in {401, 403}


def test_get_comissoes_pendentes_http(
    ambiente_http,
):
    client = ambiente_http["client"]
    Session = ambiente_http["Session"]

    criar_comissao_pendente(Session)

    resposta = client.get(
        "/api/tenant-teste/comissoes/pendentes",
        headers=cabecalho_tenant(),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["tenant_slug"] == "tenant-teste"
    assert dados["quantidade"] == 1
    assert dados["total_pendente"] == 400.0

    assert dados["comissoes"][0]["id"] == 3001
    assert (
        dados["comissoes"][0]["agendamento_id"]
        == 2001
    )


def test_bloqueia_acesso_cross_tenant_http(
    ambiente_http,
):
    client = ambiente_http["client"]

    resposta = client.get(
        "/api/outro-tenant/comissoes/pendentes",
        headers=cabecalho_tenant(
            "tenant-teste"
        ),
    )

    assert resposta.status_code == 403


def test_fluxo_http_repasse_e_historico(
    ambiente_http,
):
    client = ambiente_http["client"]
    Session = ambiente_http["Session"]

    criar_comissao_pendente(Session)

    headers = cabecalho_tenant()

    resposta_repasse = client.post(
        "/api/tenant-teste/repasses",
        headers=headers,
        json={
            "comissoes_ids": [3001],
            "observacao": "Pagamento HTTP",
        },
    )

    assert resposta_repasse.status_code == 200

    repasse = resposta_repasse.json()

    assert repasse["valor"] == 400.0
    assert repasse["profissional_nome"] == "Ricardo"
    assert repasse["comissoes_ids"] == [3001]
    assert repasse["quantidade_comissoes"] == 1

    repasse_id = repasse["id"]

    resposta_pendentes = client.get(
        "/api/tenant-teste/comissoes/pendentes",
        headers=headers,
    )

    assert resposta_pendentes.status_code == 200
    assert resposta_pendentes.json()["quantidade"] == 0
    assert (
        resposta_pendentes.json()["total_pendente"]
        == 0
    )

    resposta_historico = client.get(
        "/api/tenant-teste/repasses",
        headers=headers,
    )

    assert resposta_historico.status_code == 200

    historico = resposta_historico.json()

    assert historico["quantidade"] == 1
    assert historico["total_pago"] == 400.0

    resposta_detalhe = client.get(
        f"/api/tenant-teste/repasses/{repasse_id}",
        headers=headers,
    )

    assert resposta_detalhe.status_code == 200

    detalhe = resposta_detalhe.json()

    assert detalhe["id"] == repasse_id
    assert detalhe["valor"] == 400.0
    assert detalhe["quantidade_comissoes"] == 1
    assert detalhe["comissoes"][0]["id"] == 3001
    assert detalhe["comissoes"][0]["status"] == "pago"


def test_http_bloqueia_pagamento_duplicado(
    ambiente_http,
):
    client = ambiente_http["client"]
    Session = ambiente_http["Session"]

    criar_comissao_pendente(Session)

    headers = cabecalho_tenant()

    payload = {
        "comissoes_ids": [3001],
    }

    primeira = client.post(
        "/api/tenant-teste/repasses",
        headers=headers,
        json=payload,
    )

    assert primeira.status_code == 200

    segunda = client.post(
        "/api/tenant-teste/repasses",
        headers=headers,
        json=payload,
    )

    assert segunda.status_code == 422

    detalhe = segunda.json()["detail"]

    assert (
        "ja foram pagas"
        in detalhe
        or "outro repasse"
        in detalhe
    )


def test_repasse_inexistente_retorna_404(
    ambiente_http,
):
    client = ambiente_http["client"]

    resposta = client.get(
        "/api/tenant-teste/repasses/999999",
        headers=cabecalho_tenant(),
    )

    assert resposta.status_code == 404
    assert (
        resposta.json()["detail"]
        == "Repasse nao encontrado."
    )


@pytest.mark.parametrize(
    "papel",
    [
        "recepcao",
        "prestador",
    ],
)
@pytest.mark.parametrize(
    (
        "metodo",
        "endpoint",
        "payload",
    ),
    [
        (
            "GET",
            "/api/tenant-teste/comissoes/pendentes",
            None,
        ),
        (
            "GET",
            "/api/tenant-teste/repasses",
            None,
        ),
        (
            "GET",
            "/api/tenant-teste/repasses/999999",
            None,
        ),
        (
            "POST",
            "/api/tenant-teste/repasses",
            {
                "comissoes_ids": [3001],
            },
        ),
    ],
)
def test_rotas_financeiras_gerais_exigem_gestor(
    ambiente_http,
    papel,
    metodo,
    endpoint,
    payload,
):
    client = ambiente_http["client"]

    resposta = client.request(
        metodo,
        endpoint,
        headers=cabecalho_tenant(
            papel=papel,
        ),
        json=payload,
    )

    assert resposta.status_code == 403

    assert (
        resposta.json()["detail"]
        == "Apenas o gestor pode acessar o financeiro geral."
    )

# ==========================================================
# RELATORIO_FINANCEIRO_HTTP_TESTS_V1
# ==========================================================

def test_relatorio_financeiro_periodo_http(
    ambiente_http,
):
    client = ambiente_http["client"]
    Session = ambiente_http["Session"]

    criar_comissao_pendente(Session)

    resposta = client.get(
        (
            "/api/tenant-teste/relatorio-financeiro"
            "?data_inicio=2026-09-01"
            "&data_fim=2026-09-30"
            "&profissional_nome=Ricardo"
        ),
        headers=cabecalho_tenant(),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["tenant_slug"] == "tenant-teste"
    assert dados["profissional_nome"] == "Ricardo"
    assert dados["data_inicio"] == "2026-09-01"
    assert dados["data_fim"] == "2026-09-30"

    assert dados["quantidade_atendimentos"] == 1
    assert dados["receita_realizada"] == 1000.0

    assert dados["comissao_gerada"] == 400.0
    assert dados["comissao_paga"] == 0.0
    assert dados["comissao_pendente"] == 400.0

    assert dados["quantidade_repasses"] == 0
    assert dados["total_repasses"] == 0.0


def test_relatorio_financeiro_respeita_data_atendimento(
    ambiente_http,
):
    client = ambiente_http["client"]
    Session = ambiente_http["Session"]

    criar_comissao_pendente(Session)

    resposta = client.get(
        (
            "/api/tenant-teste/relatorio-financeiro"
            "?data_inicio=2026-10-01"
            "&data_fim=2026-10-31"
            "&profissional_nome=Ricardo"
        ),
        headers=cabecalho_tenant(),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    # O atendimento do helper e de 22/09/2026.
    # Portanto nao pode entrar no relatorio de outubro,
    # independentemente de quando a comissao foi gerada.
    assert dados["quantidade_atendimentos"] == 0
    assert dados["receita_realizada"] == 0.0
    assert dados["comissao_gerada"] == 0.0
    assert dados["comissao_pendente"] == 0.0


def test_relatorio_financeiro_rejeita_periodo_invertido(
    ambiente_http,
):
    client = ambiente_http["client"]

    resposta = client.get(
        (
            "/api/tenant-teste/relatorio-financeiro"
            "?data_inicio=2026-10-31"
            "&data_fim=2026-10-01"
        ),
        headers=cabecalho_tenant(),
    )

    assert resposta.status_code == 422
    assert (
        "data inicial"
        in resposta.json()["detail"].lower()
    )


def test_relatorio_financeiro_exige_gestor(
    ambiente_http,
):
    client = ambiente_http["client"]

    resposta = client.get(
        (
            "/api/tenant-teste/relatorio-financeiro"
            "?data_inicio=2026-09-01"
            "&data_fim=2026-09-30"
        ),
        headers=cabecalho_tenant(
            papel="prestador"
        ),
    )

    assert resposta.status_code == 403

# ==========================================================
# DATA_ATENDIMENTO_PENDENCIA_HTTP_V4
# ==========================================================

def test_pendencia_expoe_data_real_do_atendimento(
    ambiente_http,
):
    client = ambiente_http["client"]
    Session = ambiente_http["Session"]

    db = Session()

    try:
        agendamento = models.Agendamento(
            id=9101,
            barbearia_slug="tenant-teste",
            cliente_nome="Cliente Data Real",
            servico="Servico Data Real",
            horario="10:00",
            data=date(2026, 9, 30),
            valor=200.0,
            profissional="Ricardo",
            status="concluido",
        )

        comissao = models.ComissaoAtendimento(
            id=9102,
            barbearia_slug="tenant-teste",
            agendamento_id=9101,
            profissional_nome="Ricardo",
            servico="Servico Data Real",
            valor_atendimento=200.0,
            comissao_tipo="percentual",
            comissao_regra_valor=20.0,
            valor_comissao=40.0,
            status="pendente",
            gerado_em=datetime(
                2026,
                10,
                2,
                8,
                0,
                0,
            ),
        )

        db.add(agendamento)
        db.add(comissao)
        db.commit()

    finally:
        db.close()

    resposta = client.get(
        "/api/tenant-teste/comissoes/pendentes",
        headers=cabecalho_tenant(),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    item = next(
        item
        for item in dados["comissoes"]
        if item["id"] == 9102
    )

    assert item["data_atendimento"] == "2026-09-30"

    assert item["gerado_em"].startswith(
        "2026-10-02"
    )

    assert (
        item["data_atendimento"]
        != item["gerado_em"][:10]
    )
