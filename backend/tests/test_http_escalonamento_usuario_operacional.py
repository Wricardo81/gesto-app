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


def test_prestador_nao_pode_criar_usuario_gestor():
    limpar()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "prestador",
        "papel_operacional": "prestador",
        "permissoes": ["ver_agenda_propria"],
    })

    resposta = client.post(
        "/api/tenant-a/admin/usuarios-operacionais",
        json={
            "nome": "Gestor Indevido",
            "email": "gestor-indevido@teste.com",
            "senha": "SenhaTesteSegura123!",
            "papel": "gestor",
            "permissoes": ["*"],
            "ativo": True,
        },
    )

    assert resposta.status_code == 403, (
        "Falha de autorizacao: prestador conseguiu "
        f"criar gestor. HTTP {resposta.status_code}"
    )

    with Session() as db:
        usuario = (
            db.query(models.UsuarioOperacional)
            .filter(
                models.UsuarioOperacional.barbearia_slug == "tenant-a",
                models.UsuarioOperacional.email ==
                "gestor-indevido@teste.com",
            )
            .first()
        )

        assert usuario is None


def test_prestador_nao_pode_listar_usuarios():
    limpar()
    criar_usuario(ativo=False)

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "prestador",
        "papel_operacional": "prestador",
        "permissoes": ["ver_agenda_propria"],
    })

    resposta = client.get(
        "/api/tenant-a/admin/usuarios-operacionais"
    )

    assert resposta.status_code == 403, resposta.text


def test_prestador_nao_pode_promover_usuario_a_gestor():
    limpar()
    usuario_id = criar_usuario(ativo=False)

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "prestador",
        "papel_operacional": "prestador",
        "permissoes": ["ver_agenda_propria"],
    })

    resposta = client.put(
        f"/api/tenant-a/admin/usuarios-operacionais/{usuario_id}",
        json={
            "papel": "gestor",
            "permissoes": ["*"],
        },
    )

    assert resposta.status_code == 403, resposta.text

    with Session() as db:
        usuario = db.query(models.UsuarioOperacional).filter(
            models.UsuarioOperacional.id == usuario_id,
            models.UsuarioOperacional.barbearia_slug == "tenant-a",
        ).first()

        assert usuario is not None
        assert usuario.papel == "recepcao"
        assert usuario.permissoes_json == "[]"


def test_recepcao_nao_pode_criar_usuario_com_permissao_global():
    limpar()

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "recepcao",
        "papel_operacional": "recepcao",
        "permissoes": ["ver_agenda"],
    })

    resposta = client.post(
        "/api/tenant-a/admin/usuarios-operacionais",
        json={
            "nome": "Usuario Indevido",
            "email": "permissao-indevida@teste.com",
            "senha": "SenhaTesteSegura123!",
            "papel": "recepcao",
            "permissoes": ["*"],
            "ativo": True,
        },
    )

    assert resposta.status_code == 403, resposta.text

    with Session() as db:
        usuario = db.query(models.UsuarioOperacional).filter(
            models.UsuarioOperacional.barbearia_slug == "tenant-a",
            models.UsuarioOperacional.email ==
            "permissao-indevida@teste.com",
        ).first()

        assert usuario is None


def test_gestor_pode_listar_usuarios():
    limpar()
    criar_usuario(ativo=False)

    contexto_atual.clear()
    contexto_atual.update({
        "papel": "gestor",
        "papel_operacional": "gestor",
        "permissoes": ["*"],
    })

    resposta = client.get(
        "/api/tenant-a/admin/usuarios-operacionais"
    )

    assert resposta.status_code == 200, resposta.text
    assert isinstance(resposta.json(), dict)
