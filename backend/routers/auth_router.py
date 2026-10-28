import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from database import SessaoLocal
import models
from security import (
    verificar_senha,
    gerar_hash_senha,
    criar_token_acesso,
    obter_contexto_usuario_logado,
)

from services.recuperacao_senha_email_service import (
    enviar_email_recuperacao_senha,
)

router = APIRouter()

def get_db():
    db = SessaoLocal()
    try:
        yield db
    finally:
        db.close()

class RequisicaoLogin(BaseModel):
    email: str
    senha: str



class RequisicaoRecuperacaoSenha(BaseModel):
    email: str


class RequisicaoRedefinicaoSenha(BaseModel):
    token: str
    nova_senha: str

MENSAGEM_RECUPERACAO_GENERICA = (
    "Se o e-mail estiver cadastrado, "
    "a solicitacao de recuperacao foi registrada."
)

RECUPERACAO_SENHA_EXPIRA_MINUTOS = 30
RECUPERACAO_SENHA_MINIMO_CARACTERES = 8


def normalizar_email_auth(
    email: str,
) -> str:
    return str(
        email or ""
    ).strip().lower()


def calcular_hash_token_recuperacao(
    token: str,
) -> str:
    return hashlib.sha256(
        str(
            token
        ).encode(
            "utf-8"
        )
    ).hexdigest()


def gerar_token_recuperacao_senha() -> str:
    return secrets.token_urlsafe(
        32
    )


def agora_utc_sem_timezone() -> datetime:
    return datetime.now(
        UTC
    ).replace(
        tzinfo=None
    )


def invalidar_tokens_recuperacao_anteriores(
    db: Session,
    barbearia_id: int,
    momento: datetime,
) -> None:
    (
        db.query(
            models.TokenRecuperacaoSenha
        )
        .filter(
            models.TokenRecuperacaoSenha.barbearia_id
            == barbearia_id,

            models.TokenRecuperacaoSenha.usado_em
            .is_(None),
        )
        .update(
            {
                models.TokenRecuperacaoSenha.usado_em:
                    momento,
            },
            synchronize_session=False,
        )
    )


@router.post("/api/auth/login")
def fazer_login(
    credenciais: RequisicaoLogin,
    db: Session = Depends(get_db),
):
    email_normalizado = credenciais.email.strip().lower()

    usuario = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.email == email_normalizado)
        .first()
    )

    if (
        usuario
        and usuario.senha_hash
        and verificar_senha(credenciais.senha, usuario.senha_hash)
    ):
        token = criar_token_acesso(
            {
                "sub": usuario.slug,
                "tenant_slug": usuario.slug,
                "email": usuario.email,
                "role": "tenant_admin",
                "papel": "gestor",
                "perfil_operacional": "gestor",
                "papel_operacional": "gestor",
                "permissoes": ["*"],
                "nome": usuario.nome,
                "tipo_conta": "tenant_admin",
            }
        )

        return {
            "access_token": token,
            "token_type": "bearer",
            "tenant_slug": usuario.slug,
        }

    usuario_operacional = (
        db.query(models.UsuarioOperacional)
        .filter(models.UsuarioOperacional.email == email_normalizado)
        .first()
    )

    if (
        not usuario_operacional
        or not usuario_operacional.ativo
        or not usuario_operacional.senha_hash
        or not verificar_senha(
            credenciais.senha,
            usuario_operacional.senha_hash,
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="E-mail ou senha incorretos.",
        )

    import json

    try:
        permissoes = json.loads(usuario_operacional.permissoes_json or "[]")
    except json.JSONDecodeError:
        permissoes = []

    token = criar_token_acesso(
        {
            "sub": usuario_operacional.barbearia_slug,
            "tenant_slug": usuario_operacional.barbearia_slug,
            "email": usuario_operacional.email,
            "role": "tenant_admin",
            "papel": usuario_operacional.papel,
            "perfil_operacional": usuario_operacional.papel,
            "papel_operacional": usuario_operacional.papel,
            "permissoes": permissoes,
            "profissional_nome": usuario_operacional.profissional_nome,
            "usuario_operacional_id": usuario_operacional.id,
            "nome": usuario_operacional.nome,
            "tipo_conta": "usuario_operacional",
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "tenant_slug": usuario_operacional.barbearia_slug,
    }

@router.post("/api/auth/recuperar-senha")
def solicitar_recuperacao_senha(
    dados: RequisicaoRecuperacaoSenha,
    db: Session = Depends(get_db),
):
    email_normalizado = normalizar_email_auth(
        dados.email
    )

    if not email_normalizado:
        return {
            "mensagem":
                MENSAGEM_RECUPERACAO_GENERICA,
        }

    usuario = (
        db.query(
            models.Barbearia
        )
        .filter(
            models.Barbearia.email
            == email_normalizado
        )
        .first()
    )

    if (
        not usuario
        or not usuario.senha_hash
    ):
        return {
            "mensagem":
                MENSAGEM_RECUPERACAO_GENERICA,
        }

    agora = agora_utc_sem_timezone()

    invalidar_tokens_recuperacao_anteriores(
        db=db,
        barbearia_id=usuario.id,
        momento=agora,
    )

    token = gerar_token_recuperacao_senha()

    token_hash = (
        calcular_hash_token_recuperacao(
            token
        )
    )

    registro = models.TokenRecuperacaoSenha(
        barbearia_id=usuario.id,
        barbearia_slug=usuario.slug,
        email=email_normalizado,
        token_hash=token_hash,
        criado_em=agora,
        expira_em=(
            agora
            + timedelta(
                minutes=
                    RECUPERACAO_SENHA_EXPIRA_MINUTOS
            )
        ),
        usado_em=None,
    )

    db.add(
        registro
    )

    db.commit()

    # A resposta publica permanece generica,
    # inclusive quando o transporte de email falhar.
    #
    # Isso evita revelar se uma conta existe.
    #
    # Nunca registrar o token puro.
    try:
        enviar_email_recuperacao_senha(
            email_destino=
                email_normalizado,

            token=
                token,
        )
    except Exception:
        pass

    return {
        "mensagem":
            MENSAGEM_RECUPERACAO_GENERICA,
    }


@router.post("/api/auth/redefinir-senha")
def redefinir_senha_com_token(
    dados: RequisicaoRedefinicaoSenha,
    db: Session = Depends(get_db),
):
    token = str(
        dados.token or ""
    ).strip()

    nova_senha = str(
        dados.nova_senha or ""
    )

    if not token:
        raise HTTPException(
            status_code=400,
            detail="Token invalido ou expirado.",
        )

    if (
        len(
            nova_senha
        )
        < RECUPERACAO_SENHA_MINIMO_CARACTERES
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "A nova senha deve possuir "
                "pelo menos 8 caracteres."
            ),
        )

    token_hash = (
        calcular_hash_token_recuperacao(
            token
        )
    )

    registro = (
        db.query(
            models.TokenRecuperacaoSenha
        )
        .filter(
            models.TokenRecuperacaoSenha.token_hash
            == token_hash
        )
        .with_for_update()
        .first()
    )

    agora = agora_utc_sem_timezone()

    if (
        not registro
        or registro.usado_em is not None
        or registro.expira_em <= agora
    ):
        raise HTTPException(
            status_code=400,
            detail="Token invalido ou expirado.",
        )

    usuario = (
        db.query(
            models.Barbearia
        )
        .filter(
            models.Barbearia.id
            == registro.barbearia_id,

            models.Barbearia.slug
            == registro.barbearia_slug,
        )
        .first()
    )

    if not usuario:
        raise HTTPException(
            status_code=400,
            detail="Token invalido ou expirado.",
        )

    usuario.senha_hash = gerar_hash_senha(
        nova_senha
    )

    invalidar_tokens_recuperacao_anteriores(
        db=db,
        barbearia_id=usuario.id,
        momento=agora,
    )

    db.commit()

    return {
        "mensagem":
            "Senha redefinida com sucesso.",
    }


@router.get("/api/auth/me")
def obter_meu_contexto(
    contexto: dict = Depends(obter_contexto_usuario_logado),
):
    return {
        "autenticado": True,
        "usuario": {
            "sub": contexto.get("sub"),
            "email": contexto.get("email"),
            "role": contexto.get("role"),
            "papel": contexto.get("papel"),
            "permissoes": contexto.get("permissoes", []),
            "profissional_nome": contexto.get("profissional_nome"),
            "usuario_operacional_id": contexto.get("usuario_operacional_id"),
            "nome": contexto.get("nome"),
        },
        "tenant": {
            "slug": contexto.get("tenant_slug"),
            "id": contexto.get("tenant_id"),
        },
    }

@router.get("/api/auth/perfis-operacionais")
def listar_perfis_operacionais(
    _contexto: dict = Depends(obter_contexto_usuario_logado),
):
    return {
        "perfis": [
            {
                "codigo": "gestor",
                "nome": "Gestor",
                "descricao": "Acesso total ao painel, financeiro, equipe, servicos, agenda e configuracoes.",
                "permissoes_padrao": ["*"],
            },
            {
                "codigo": "recepcao",
                "nome": "Recep\u00e7\u00e3o",
                "descricao": "Atendimento operacional com foco em agenda, clientes, remarcacoes e fila de espera.",
                "permissoes_padrao": [
                    "ver_dashboard",
                    "ver_agenda_geral",
                    "criar_agendamento",
                    "editar_agendamento",
                    "cancelar_agendamento",
                    "marcar_falta",
                    "ver_clientes",
                    "criar_cliente",
                    "editar_cliente",
                    "ver_servicos",
                    "ver_profissionais",
                    "ver_fila_espera",
                    "gerenciar_fila_espera",
                ],
            },
            {
                "codigo": "prestador",
                "nome": "Prestador",
                "descricao": "Profissional que acompanha a propria agenda, atendimentos e resumo financeiro individual.",
                "permissoes_padrao": [
                    "ver_agenda_propria",
                    "concluir_agendamento",
                    "marcar_falta",
                    "ver_clientes_dos_proprios_atendimentos",
                    "ver_financeiro_proprio",
                    "ver_comissao_propria",
                ],
            },
        ]
    }
