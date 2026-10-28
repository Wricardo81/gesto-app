from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from main import app
from routers import agendamento_router, cliente_router
from security import criar_token_acesso


@pytest.fixture()
def ambiente_recuperacao_avaliacao():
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

    models.AvaliacaoAtendimento.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.RecuperacaoAvaliacao.__table__.create(
        bind=engine,
        checkfirst=True,
    )

    models.InteracaoClienteCRM.__table__.create(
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

    app.dependency_overrides[
        cliente_router.get_db
    ] = override_get_db

    db = Session()

    try:
        agendamento_um = models.Agendamento(
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Insatisfeito",
            telefone_cliente="(81) 99999-1111",
            servico="Corte",
            profissional="Ana",
            data=date(2026, 10, 1),
            horario="10:00",
            valor=80,
            status="concluido",
        )

        agendamento_dois = models.Agendamento(
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Critico",
            telefone_cliente="(81) 99999-2222",
            servico="Barba",
            profissional="Bruno",
            data=date(2026, 10, 2),
            horario="11:00",
            valor=60,
            status="concluido",
        )

        agendamento_ok = models.Agendamento(
            barbearia_slug="tenant-a",
            cliente_nome="Cliente Satisfeito",
            telefone_cliente="(81) 99999-3333",
            servico="Corte",
            profissional="Ana",
            data=date(2026, 10, 3),
            horario="12:00",
            valor=90,
            status="concluido",
        )

        outro_tenant = models.Agendamento(
            barbearia_slug="tenant-b",
            cliente_nome="Outro Tenant",
            telefone_cliente="(81) 98888-9999",
            servico="Corte",
            profissional="Carlos",
            data=date(2026, 10, 4),
            horario="13:00",
            valor=70,
            status="concluido",
        )

        db.add_all(
            [
                agendamento_um,
                agendamento_dois,
                agendamento_ok,
                outro_tenant,
            ]
        )

        db.flush()

        db.add_all(
            [
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=agendamento_um.id,
                    nota=2,
                    comentario="Atendimento demorou.",
                    criado_em=datetime(
                        2026, 10, 6, 9, 0
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=agendamento_dois.id,
                    nota=1,
                    comentario="Nao gostei.",
                    criado_em=datetime(
                        2026, 10, 6, 10, 0
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-a",
                    agendamento_id=agendamento_ok.id,
                    nota=5,
                    comentario="Excelente.",
                    criado_em=datetime(
                        2026, 10, 6, 8, 0
                    ),
                ),
                models.AvaliacaoAtendimento(
                    barbearia_slug="tenant-b",
                    agendamento_id=outro_tenant.id,
                    nota=1,
                    comentario="Nao pode vazar.",
                    criado_em=datetime(
                        2026, 10, 6, 11, 0
                    ),
                ),
            ]
        )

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

        app.dependency_overrides.pop(
            cliente_router.get_db,
            None,
        )


def token(
    tenant="tenant-a",
    papel="gestor",
    permissoes=None,
):
    import json
    from database import SessaoLocal

    if permissoes is None:
        permissoes = ["*"]

    permissoes = list(permissoes)
    operacional = papel in {"recepcao", "prestador"}

    # Identidade ficticia exclusiva por empresa e papel.
    email = f"{papel}-{tenant}@teste.invalid"

    payload = {
        "sub": tenant,
        "tenant_slug": tenant,
        "role": "tenant_admin",
        "nome": "Usuario de Teste",
        "email": email,
    }

    with SessaoLocal() as db:
        if operacional:
            usuario = models.UsuarioOperacional(
                barbearia_slug=tenant,
                nome="Usuario Operacional de Teste",
                email=email,
                senha_hash="hash-ficticio",
                papel=papel,
                permissoes_json=json.dumps(permissoes),
                ativo=True,
            )
            db.add(usuario)
            db.commit()
            db.refresh(usuario)

            payload.update({
                "tipo_conta": "usuario_operacional",
                "usuario_operacional_id": usuario.id,
                "papel": papel,
                "permissoes": permissoes,
            })

        else:
            empresa = (
                db.query(models.Barbearia)
                .filter(models.Barbearia.slug == tenant)
                .first()
            )

            if empresa is None:
                empresa = models.Barbearia(
                    nome="Empresa Ficticia de Testes",
                    slug=tenant,
                    email=email,
                )
                db.add(empresa)
            else:
                empresa.email = email

            db.commit()

            payload.update({
                "tipo_conta": "tenant_admin",
                "papel": papel,
                "permissoes": permissoes,
            })

    return criar_token_acesso(payload)




def headers(**kwargs):
    return {
        "Authorization":
            f"Bearer {token(**kwargs)}"
    }


def test_resumo_lista_apenas_notas_um_e_dois(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    fila = dados["recuperacoes_prioritarias"]

    assert len(fila) == 2

    assert {
        item["nota"]
        for item in fila
    } == {1, 2}

    assert {
        item["cliente_nome"]
        for item in fila
    } == {
        "Cliente Insatisfeito",
        "Cliente Critico",
    }

    assert {
        item["telefone_cliente"]
        for item in fila
    } == {
        "81999991111",
        "81999992222",
    }


def test_resumo_nao_vaza_outro_tenant(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta.status_code == 200

    fila = resposta.json()[
        "recuperacoes_prioritarias"
    ]

    assert all(
        item["cliente_nome"] != "Outro Tenant"
        for item in fila
    )

    assert all(
        item["comentario"] != "Nao pode vazar."
        for item in fila
    )


def test_crm_aceita_recuperacao_avaliacao(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.post(
        (
            "/api/tenant-a/admin/clientes/"
            "81999991111/interacoes"
        ),
        headers=headers(),
        json={
            "tipo": "recuperacao_avaliacao",
            "cliente_nome":
                "Cliente Insatisfeito",
        },
    )

    assert resposta.status_code == 201

    interacao = resposta.json()["interacao"]

    assert (
        interacao["tipo"]
        == "recuperacao_avaliacao"
    )

    assert interacao["canal"] == "whatsapp"
    assert interacao["usuario_papel"] == "gestor"


def test_crm_mantem_rejeicao_de_tipo_invalido(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.post(
        (
            "/api/tenant-a/admin/clientes/"
            "81999991111/interacoes"
        ),
        headers=headers(),
        json={
            "tipo": "tipo_invalido",
        },
    )

    assert resposta.status_code == 422


def test_prestador_sem_permissao_nao_registra_recuperacao(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta = client.post(
        (
            "/api/tenant-a/admin/clientes/"
            "81999991111/interacoes"
        ),
        headers=headers(
            papel="prestador",
            permissoes=[],
        ),
        json={
            "tipo": "recuperacao_avaliacao",
        },
    )

    assert resposta.status_code == 403


def obter_avaliacao_negativa_da_fila(
    client,
):
    resposta = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta.status_code == 200

    fila = resposta.json()[
        "recuperacoes_prioritarias"
    ]

    assert fila

    return fila[0]["avaliacao_id"]


def test_inicia_consulta_e_conclui_recuperacao_avaliacao(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    avaliacao_id = obter_avaliacao_negativa_da_fila(
        client
    )

    inicio = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert inicio.status_code == 201

    recuperacao = inicio.json()["recuperacao"]

    assert recuperacao["avaliacao_id"] == avaliacao_id
    assert recuperacao["status"] == "em_contato"
    assert recuperacao["iniciado_em"]
    assert recuperacao["concluido_em"] is None

    consulta = client.get(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert consulta.status_code == 200
    assert (
        consulta.json()["recuperacao"]["status"]
        == "em_contato"
    )

    conclusao = client.put(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao/status"
        ),
        headers=headers(),
        json={
            "status": "recuperado",
        },
    )

    assert conclusao.status_code == 200

    recuperacao_final = (
        conclusao.json()["recuperacao"]
    )

    assert (
        recuperacao_final["status"]
        == "recuperado"
    )

    assert recuperacao_final["concluido_em"]


def test_inicio_recuperacao_e_idempotente_enquanto_em_contato(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    avaliacao_id = obter_avaliacao_negativa_da_fila(
        client
    )

    primeira = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    segunda = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert primeira.status_code == 201
    assert segunda.status_code == 201

    assert (
        primeira.json()["recuperacao"]["id"]
        == segunda.json()["recuperacao"]["id"]
    )


def test_rejeita_status_de_recuperacao_invalido(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    avaliacao_id = obter_avaliacao_negativa_da_fila(
        client
    )

    inicio = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert inicio.status_code == 201

    resposta = client.put(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao/status"
        ),
        headers=headers(),
        json={
            "status": "talvez",
        },
    )

    assert resposta.status_code == 422


def test_nao_altera_recuperacao_ja_encerrada(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    avaliacao_id = obter_avaliacao_negativa_da_fila(
        client
    )

    inicio = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert inicio.status_code == 201

    encerramento = client.put(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao/status"
        ),
        headers=headers(),
        json={
            "status": "nao_recuperado",
        },
    )

    assert encerramento.status_code == 200

    tentativa = client.put(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao/status"
        ),
        headers=headers(),
        json={
            "status": "recuperado",
        },
    )

    assert tentativa.status_code == 409


def test_recuperacao_respeita_permissao_admin(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    avaliacao_id = obter_avaliacao_negativa_da_fila(
        client
    )

    resposta = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(
            papel="prestador",
            permissoes=[],
        ),
    )

    assert resposta.status_code == 403


def test_recuperacao_nao_encontra_avaliacao_de_outro_tenant(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    Session = ambiente_recuperacao_avaliacao[
        "Session"
    ]

    db = Session()

    try:
        avaliacao_outro_tenant = (
            db.query(models.AvaliacaoAtendimento)
            .filter(
                models.AvaliacaoAtendimento.barbearia_slug
                == "tenant-b",
            )
            .first()
        )

        assert avaliacao_outro_tenant is not None

        avaliacao_id = avaliacao_outro_tenant.id

    finally:
        db.close()

    resposta = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert resposta.status_code == 404

    consulta = client.get(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert consulta.status_code == 404

def test_resumo_expoe_estado_persistente_da_recuperacao(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resposta_inicial = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta_inicial.status_code == 200

    fila_inicial = resposta_inicial.json()[
        "recuperacoes_prioritarias"
    ]

    item_inicial = fila_inicial[0]

    assert item_inicial["recuperacao"] is None

    avaliacao_id = item_inicial["avaliacao_id"]

    inicio = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert inicio.status_code == 201

    resposta_em_contato = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta_em_contato.status_code == 200

    item_em_contato = next(
        item
        for item in resposta_em_contato.json()[
            "recuperacoes_prioritarias"
        ]
        if item["avaliacao_id"] == avaliacao_id
    )

    assert (
        item_em_contato["recuperacao"]["status"]
        == "em_contato"
    )

    conclusao = client.put(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao/status"
        ),
        headers=headers(),
        json={
            "status": "recuperado",
        },
    )

    assert conclusao.status_code == 200

    resposta_final = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resposta_final.status_code == 200

    item_final = next(
        item
        for item in resposta_final.json()[
            "recuperacoes_prioritarias"
        ]
        if item["avaliacao_id"] == avaliacao_id
    )

    assert (
        item_final["recuperacao"]["status"]
        == "recuperado"
    )

    assert (
        item_final["recuperacao"]["concluido_em"]
        is not None
    )


def test_metricas_recuperacao_acompanham_fluxo_recuperado(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    inicial = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert inicial.status_code == 200

    metricas_iniciais = inicial.json()[
        "metricas_recuperacao"
    ]

    assert metricas_iniciais == {
        "em_contato": 0,
        "recuperados": 0,
        "nao_recuperados": 0,
        "encerrados": 0,
        "taxa_recuperacao": 0.0,
    }

    avaliacao_id = (
        inicial.json()[
            "recuperacoes_prioritarias"
        ][0]["avaliacao_id"]
    )

    inicio = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert inicio.status_code == 201

    em_contato = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert em_contato.status_code == 200

    metricas_em_contato = em_contato.json()[
        "metricas_recuperacao"
    ]

    assert metricas_em_contato["em_contato"] == 1
    assert metricas_em_contato["recuperados"] == 0
    assert metricas_em_contato["encerrados"] == 0
    assert (
        metricas_em_contato["taxa_recuperacao"]
        == 0.0
    )

    conclusao = client.put(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao/status"
        ),
        headers=headers(),
        json={
            "status": "recuperado",
        },
    )

    assert conclusao.status_code == 200

    final = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert final.status_code == 200

    metricas_finais = final.json()[
        "metricas_recuperacao"
    ]

    assert metricas_finais["em_contato"] == 0
    assert metricas_finais["recuperados"] == 1
    assert metricas_finais["nao_recuperados"] == 0
    assert metricas_finais["encerrados"] == 1
    assert (
        metricas_finais["taxa_recuperacao"]
        == 100.0
    )


def test_metricas_recuperacao_registram_nao_recuperado(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    resumo = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resumo.status_code == 200

    avaliacao_id = (
        resumo.json()[
            "recuperacoes_prioritarias"
        ][0]["avaliacao_id"]
    )

    inicio = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert inicio.status_code == 201

    conclusao = client.put(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao/status"
        ),
        headers=headers(),
        json={
            "status": "nao_recuperado",
        },
    )

    assert conclusao.status_code == 200

    final = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert final.status_code == 200

    metricas = final.json()[
        "metricas_recuperacao"
    ]

    assert metricas["em_contato"] == 0
    assert metricas["recuperados"] == 0
    assert metricas["nao_recuperados"] == 1
    assert metricas["encerrados"] == 1
    assert metricas["taxa_recuperacao"] == 0.0


def test_retorno_pos_recuperacao_acompanha_novo_agendamento_e_conclusao(
    ambiente_recuperacao_avaliacao,
):
    client = ambiente_recuperacao_avaliacao[
        "client"
    ]

    Session = ambiente_recuperacao_avaliacao[
        "Session"
    ]

    resumo_inicial = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resumo_inicial.status_code == 200

    item_inicial = resumo_inicial.json()[
        "recuperacoes_prioritarias"
    ][0]

    avaliacao_id = item_inicial["avaliacao_id"]

    inicio = client.post(
        (
            f"/api/tenant-a/admin/avaliacoes/"
            f"{avaliacao_id}/recuperacao"
        ),
        headers=headers(),
    )

    assert inicio.status_code == 201

    resumo_aguardando = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resumo_aguardando.status_code == 200

    item_aguardando = next(
        item
        for item in resumo_aguardando.json()[
            "recuperacoes_prioritarias"
        ]
        if item["avaliacao_id"] == avaliacao_id
    )

    assert (
        item_aguardando[
            "retorno_pos_recuperacao"
        ]["codigo"]
        == "aguardando"
    )

    iniciado_em = datetime.fromisoformat(
        inicio.json()["recuperacao"]["iniciado_em"]
    )

    db = Session()

    try:
        novo_agendamento = models.Agendamento(
            barbearia_slug="tenant-a",
            cliente_nome=item_aguardando[
                "cliente_nome"
            ],
            telefone_cliente=item_aguardando[
                "telefone_cliente"
            ],
            servico="Retorno",
            profissional="Ana",
            data=date(2026, 10, 20),
            horario="14:00",
            valor=100,
            status="confirmado",
            criado_em=(
                iniciado_em
                + timedelta(minutes=5)
            ),
        )

        db.add(novo_agendamento)
        db.commit()
        db.refresh(novo_agendamento)

        novo_agendamento_id = (
            novo_agendamento.id
        )

    finally:
        db.close()

    resumo_agendado = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resumo_agendado.status_code == 200

    item_agendado = next(
        item
        for item in resumo_agendado.json()[
            "recuperacoes_prioritarias"
        ]
        if item["avaliacao_id"] == avaliacao_id
    )

    retorno_agendado = item_agendado[
        "retorno_pos_recuperacao"
    ]

    assert retorno_agendado["codigo"] == "agendado"
    assert (
        retorno_agendado["agendamento_id"]
        == novo_agendamento_id
    )

    metricas_agendado = resumo_agendado.json()[
        "metricas_retorno_recuperacao"
    ]

    assert metricas_agendado["acompanhadas"] == 1
    assert metricas_agendado["aguardando"] == 0
    assert metricas_agendado["novo_agendamento"] == 1
    assert metricas_agendado["conclusao_posterior"] == 0
    assert metricas_agendado["sinal_retorno"] == 1
    assert (
        metricas_agendado["taxa_sinal_retorno"]
        == 100.0
    )

    db = Session()

    try:
        agendamento = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id
                == novo_agendamento_id
            )
            .first()
        )

        assert agendamento is not None

        agendamento.status = "concluido"

        db.commit()

    finally:
        db.close()

    resumo_concluido = client.get(
        "/api/tenant-a/admin/avaliacoes/resumo",
        headers=headers(),
    )

    assert resumo_concluido.status_code == 200

    item_concluido = next(
        item
        for item in resumo_concluido.json()[
            "recuperacoes_prioritarias"
        ]
        if item["avaliacao_id"] == avaliacao_id
    )

    retorno_concluido = item_concluido[
        "retorno_pos_recuperacao"
    ]

    assert (
        retorno_concluido["codigo"]
        == "concluido"
    )

    assert (
        retorno_concluido["agendamento_id"]
        == novo_agendamento_id
    )

    metricas_concluido = resumo_concluido.json()[
        "metricas_retorno_recuperacao"
    ]

    assert metricas_concluido["acompanhadas"] == 1
    assert metricas_concluido["aguardando"] == 0
    assert metricas_concluido["novo_agendamento"] == 0
    assert (
        metricas_concluido["conclusao_posterior"]
        == 1
    )
    assert metricas_concluido["sinal_retorno"] == 1
    assert (
        metricas_concluido["taxa_sinal_retorno"]
        == 100.0
    )
