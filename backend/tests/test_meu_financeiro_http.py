from datetime import datetime

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from routers import comissao_router


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

Session = sessionmaker(bind=engine)

models.ComissaoAtendimento.__table__.create(
    bind=engine
)

models.RepasseProfissional.__table__.create(
    bind=engine
)


def get_db_teste():
    db = Session()

    try:
        yield db
    finally:
        db.close()


def tenant_autorizado_teste():
    return "tenant-teste"


contexto_atual = {
    "papel": "prestador",
    "papel_operacional": "prestador",
    "permissoes": [
        "ver_financeiro_proprio",
        "ver_comissao_propria",
    ],
    "profissional_nome": "Ricardo",
    "email": "ricardo@teste.local",
}


def contexto_usuario_teste():
    return contexto_atual


app = FastAPI()
app.include_router(comissao_router.router)

app.dependency_overrides[
    comissao_router.get_db
] = get_db_teste

app.dependency_overrides[
    comissao_router.validar_tenant_logado
] = tenant_autorizado_teste

app.dependency_overrides[
    comissao_router.obter_contexto_usuario_logado
] = contexto_usuario_teste

client = TestClient(app)


def limpar_banco():
    db = Session()

    try:
        db.query(
            models.ComissaoAtendimento
        ).delete()

        db.query(
            models.RepasseProfissional
        ).delete()

        db.commit()
    finally:
        db.close()


def preparar_dados():
    limpar_banco()

    db = Session()

    try:
        repasse = models.RepasseProfissional(
            barbearia_slug="tenant-teste",
            profissional_nome="Ricardo",
            valor=120.0,
            pago_em=datetime(
                2026, 10, 1, 12, 0, 0
            ),
        )

        db.add(repasse)
        db.flush()

        db.add_all([
            models.ComissaoAtendimento(
                barbearia_slug="tenant-teste",
                agendamento_id=1,
                profissional_nome="Ricardo",
                servico="Corte",
                valor_atendimento=600.0,
                comissao_tipo="percentual",
                comissao_regra_valor=20.0,
                valor_comissao=120.0,
                status="pago",
                repasse_id=repasse.id,
                pago_em=datetime(
                    2026, 10, 1, 12, 0, 0
                ),
            ),
            models.ComissaoAtendimento(
                barbearia_slug="tenant-teste",
                agendamento_id=2,
                profissional_nome="Ricardo",
                servico="Barba",
                valor_atendimento=300.0,
                comissao_tipo="percentual",
                comissao_regra_valor=20.0,
                valor_comissao=60.0,
                status="pendente",
            ),
            models.ComissaoAtendimento(
                barbearia_slug="tenant-teste",
                agendamento_id=3,
                profissional_nome="Outro",
                servico="Corte",
                valor_atendimento=9999.0,
                comissao_tipo="percentual",
                comissao_regra_valor=50.0,
                valor_comissao=4999.5,
                status="pendente",
            ),
        ])

        db.commit()

    finally:
        db.close()


def test_prestador_consulta_apenas_proprio_financeiro():
    preparar_dados()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "prestador",
        "papel_operacional": "prestador",
        "permissoes": [
            "ver_financeiro_proprio",
            "ver_comissao_propria",
        ],
        "profissional_nome": "Ricardo",
        "email": "ricardo@teste.local",
    })

    resposta = client.get(
        "/api/tenant-teste/meu-financeiro"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["profissional"] == "Ricardo"
    assert dados["quantidade_atendimentos"] == 2
    assert dados["producao_total"] == 900.0
    assert dados["comissao_total"] == 180.0
    assert dados["comissao_pendente"] == 60.0
    assert dados["total_recebido"] == 120.0


def test_nao_aceita_profissional_escolhido_por_query():
    preparar_dados()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "prestador",
        "papel_operacional": "prestador",
        "permissoes": [
            "ver_financeiro_proprio",
        ],
        "profissional_nome": "Ricardo",
    })

    resposta = client.get(
        "/api/tenant-teste/meu-financeiro"
        "?profissional_nome=Outro"
    )

    assert resposta.status_code == 200

    dados = resposta.json()

    assert dados["profissional"] == "Ricardo"
    assert dados["producao_total"] == 900.0


def test_prestador_sem_permissao_recebe_403():
    limpar_banco()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "prestador",
        "papel_operacional": "prestador",
        "permissoes": [],
        "profissional_nome": "Ricardo",
    })

    resposta = client.get(
        "/api/tenant-teste/meu-financeiro"
    )

    assert resposta.status_code == 403


def test_gestor_nao_usa_endpoint_financeiro_proprio():
    limpar_banco()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "gestor",
        "papel_operacional": "gestor",
        "permissoes": ["*"],
        "profissional_nome": None,
    })

    resposta = client.get(
        "/api/tenant-teste/meu-financeiro"
    )

    assert resposta.status_code == 403