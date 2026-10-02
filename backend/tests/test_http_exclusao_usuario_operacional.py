from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from routers import usuario_operacional_router


engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

Session = sessionmaker(bind=engine)

models.UsuarioOperacional.__table__.create(
    bind=engine
)


contexto_atual = {
    "papel": "gestor",
    "papel_operacional": "gestor",
    "permissoes": ["*"],
}


def get_db_teste():
    db = Session()

    try:
        yield db
    finally:
        db.close()


def validar_tenant_teste():
    return "tenant-a"


def contexto_teste():
    return contexto_atual


app = FastAPI()
app.include_router(
    usuario_operacional_router.router
)

app.dependency_overrides[
    usuario_operacional_router.get_db
] = get_db_teste

app.dependency_overrides[
    usuario_operacional_router.validar_tenant_logado
] = validar_tenant_teste

app.dependency_overrides[
    usuario_operacional_router.obter_contexto_usuario_logado
] = contexto_teste

client = TestClient(app)


def limpar():
    db = Session()

    try:
        db.query(
            models.UsuarioOperacional
        ).delete()

        db.commit()

    finally:
        db.close()


def criar_usuario(
    *,
    tenant="tenant-a",
    ativo=False,
    email="usuario@teste.com",
):
    db = Session()

    try:
        usuario = models.UsuarioOperacional(
            barbearia_slug=tenant,
            nome="Usuario Teste",
            email=email,
            senha_hash="hash-teste",
            papel="recepcao",
            permissoes_json="[]",
            profissional_nome=None,
            ativo=ativo,
        )

        db.add(usuario)
        db.commit()
        db.refresh(usuario)

        return usuario.id

    finally:
        db.close()


def test_gestor_exclui_usuario_inativo():
    limpar()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "gestor",
        "papel_operacional": "gestor",
        "permissoes": ["*"],
    })

    usuario_id = criar_usuario(
        ativo=False
    )

    resposta = client.delete(
        (
            "/api/tenant-a/admin/"
            f"usuarios-operacionais/{usuario_id}"
        )
    )

    assert resposta.status_code == 200

    db = Session()

    try:
        usuario = (
            db.query(models.UsuarioOperacional)
            .filter(
                models.UsuarioOperacional.id
                == usuario_id
            )
            .first()
        )

        assert usuario is None

    finally:
        db.close()


def test_nao_exclui_usuario_ativo():
    limpar()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "gestor",
        "papel_operacional": "gestor",
        "permissoes": ["*"],
    })

    usuario_id = criar_usuario(
        ativo=True
    )

    resposta = client.delete(
        (
            "/api/tenant-a/admin/"
            f"usuarios-operacionais/{usuario_id}"
        )
    )

    assert resposta.status_code == 409

    assert (
        "Desative o acesso"
        in resposta.json()["detail"]
    )


def test_nao_exclui_usuario_de_outro_tenant():
    limpar()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "gestor",
        "papel_operacional": "gestor",
        "permissoes": ["*"],
    })

    usuario_id = criar_usuario(
        tenant="tenant-b",
        ativo=False,
    )

    resposta = client.delete(
        (
            "/api/tenant-a/admin/"
            f"usuarios-operacionais/{usuario_id}"
        )
    )

    assert resposta.status_code == 404


def test_prestador_nao_pode_excluir():
    limpar()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "prestador",
        "papel_operacional": "prestador",
        "permissoes": [
            "ver_agenda_propria"
        ],
    })

    usuario_id = criar_usuario(
        ativo=False
    )

    resposta = client.delete(
        (
            "/api/tenant-a/admin/"
            f"usuarios-operacionais/{usuario_id}"
        )
    )

    assert resposta.status_code == 403

    db = Session()

    try:
        usuario = (
            db.query(models.UsuarioOperacional)
            .filter(
                models.UsuarioOperacional.id
                == usuario_id
            )
            .first()
        )

        assert usuario is not None

    finally:
        db.close()