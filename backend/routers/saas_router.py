import secrets
from datetime import UTC, date, datetime, timedelta
import unicodedata
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
import re
from services.politica_acesso_assinatura import (
    registrar_decisao_administrativa,
)
from services.trial_service import garantir_periodo_trial
import models
from services.ciclo_vida_assinatura_service import (
    capturar_estado_assinatura,
    registrar_evento_ciclo_vida_assinatura,
)
from services.risco_churn_service import (
    avaliar_risco_churn,
    coletar_sinais_risco_churn,
)
from services.retencao_historico_service import (
    calcular_metricas_retencao_historica,
)
from database import SessaoLocal
from security import (
    criar_token_acesso,
    gerar_hash_senha,
    obter_saas_admin_logado,
    verificar_senha,
)
from settings import settings
from typing import Optional


router = APIRouter(
    prefix="/api/saas",
    tags=["Painel Mestre SaaS"],
)


def normalizar_slug_publico(texto: str) -> str:
    texto = texto.strip().lower()

    texto = unicodedata.normalize("NFD", texto)
    texto = "".join(
        caractere
        for caractere in texto
        if unicodedata.category(caractere) != "Mn"
    )

    texto = re.sub(r"[^a-z0-9]+", "-", texto)
    texto = texto.strip("-")

    return texto or "empresa"


def gerar_slug_unico_empresa(db: Session, nome: str) -> str:
    slug_base = normalizar_slug_publico(nome)
    slug = slug_base
    contador = 2

    while (
        db.query(models.Barbearia)
        .filter(models.Barbearia.slug == slug)
        .first()
    ):
        slug = f"{slug_base}-{contador}"
        contador += 1

    return slug


def get_db():
    db = SessaoLocal()

    try:
        yield db

    finally:
        db.close()


class RequisicaoLoginSaaS(BaseModel):
    email: EmailStr
    senha: str = Field(
        min_length=8,
        max_length=72,
    )


class NovaBarbearia(BaseModel):
    nome: str = Field(
        min_length=2,
        max_length=120,
    )

    slug: str = Field(
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )

    email: EmailStr

    senha: str = Field(
        min_length=8,
        max_length=72,
    )

class AtualizacaoFinanceiraBarbearia(BaseModel):
    plano_nome: str | None = None
    valor_mensal: float | None = None
    status_pagamento: str | None = None
    vencimento_plano: str | None = None
    dias_tolerancia: int | None = None
    marcar_como_pago: bool = False


class AtualizarAtivacaoEmpresaSaas(BaseModel):
    ativa: bool


class AtualizacaoDadosBarbearia(BaseModel):
    nome: str | None = Field(
        default=None,
        min_length=2,
        max_length=120,
    )

    slug: str | None = Field(
        default=None,
        min_length=3,
        max_length=80,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )

    email: EmailStr | None = None

    plano_ativo: bool | None = None


class AtualizacaoAudienciaEngenhariaBitsSaas(BaseModel):
    aceita_email: bool
    aceita_whatsapp: bool
    aceita_comunicacoes_produto: bool

    consentimento_origem: str = Field(
        min_length=3,
        max_length=60,
    )


class RedefinicaoSenhaBarbearia(BaseModel):
    nova_senha: str = Field(
        min_length=8,
        max_length=72,
    )


class ExcluirEmpresaTesteSaas(BaseModel):
    confirmacao: str


class CadastroPublicoEmpresa(BaseModel):
    nome: str = Field(min_length=3, max_length=120)
    responsavel: str = Field(min_length=3, max_length=120)
    email: EmailStr
    telefone: str = Field(min_length=8, max_length=30)
    senha: str = Field(min_length=6, max_length=72)
    tipo_negocio: str | None = Field(default=None, max_length=80)
    plano_codigo: str | None = Field(default="teste", max_length=30)


STATUS_PAGAMENTO_VALIDOS = {
    "em_dia",
    "pendente",
    "vencido",
    "cancelado",
    "teste",
}


def converter_data_opcional(data_texto: str | None) -> date | None:
    if not data_texto:
        return None

    try:
        return datetime.strptime(
            data_texto,
            "%Y-%m-%d",
        ).date()

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Data inválida. Use o formato YYYY-MM-DD.",
        )


def calcular_acesso_financeiro(barbearia: models.Barbearia) -> dict:
    status_pagamento = getattr(
        barbearia,
        "status_pagamento",
        "em_dia",
    ) or "em_dia"

    vencimento = getattr(
        barbearia,
        "vencimento_plano",
        None,
    )

    dias_tolerancia = int(
        getattr(
            barbearia,
            "dias_tolerancia",
            3,
        ) or 0
    )

    hoje = date.today()

    dias_em_atraso = 0
    pagamento_vencido = False
    acesso_financeiro_ativo = True

    if vencimento and hoje > vencimento:
        dias_em_atraso = (hoje - vencimento).days
        pagamento_vencido = True

    if status_pagamento in {"cancelado", "vencido"}:
        acesso_financeiro_ativo = False

    if (
        pagamento_vencido
        and dias_em_atraso > dias_tolerancia
        and status_pagamento not in {"teste"}
    ):
        acesso_financeiro_ativo = False

    return {
        "pagamento_vencido": pagamento_vencido,
        "dias_em_atraso": dias_em_atraso,
        "acesso_financeiro_ativo": acesso_financeiro_ativo,
    }


def validar_slug_email_unicos(
    db: Session,
    barbearia_id: int,
    slug: str | None,
    email: str | None,
):
    filtros = []

    if slug:
        filtros.append(
            models.Barbearia.slug == slug
        )

    if email:
        filtros.append(
            models.Barbearia.email == email
        )

    if not filtros:
        return

    existente = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.id != barbearia_id,
            or_(*filtros),
        )
        .first()
    )

    if existente:
        raise HTTPException(
            status_code=409,
            detail="Slug ou e-mail já está em uso por outra empresa.",
        )




def serializar_audiencia_engenharia_bits_saas(
    barbearia,
    audiencia=None,
) -> dict:
    email = (
        getattr(
            audiencia,
            "email",
            None,
        )
        if audiencia is not None
        else None
    )

    whatsapp = (
        getattr(
            audiencia,
            "whatsapp",
            None,
        )
        if audiencia is not None
        else None
    )

    if not email:
        email = str(
            getattr(
                barbearia,
                "email",
                None,
            )
            or ""
        ).strip().lower() or None

    if not whatsapp:
        whatsapp = obter_whatsapp_audiencia_empresa(
            barbearia
        )

    return {
        "barbearia_id": barbearia.id,
        "tenant_slug": barbearia.slug,
        "nome": barbearia.nome,
        "email": email,
        "whatsapp": whatsapp,
        "aceita_email": bool(
            getattr(
                audiencia,
                "aceita_email",
                False,
            )
        ),
        "aceita_whatsapp": bool(
            getattr(
                audiencia,
                "aceita_whatsapp",
                False,
            )
        ),
        "aceita_comunicacoes_produto": bool(
            getattr(
                audiencia,
                "aceita_comunicacoes_produto",
                False,
            )
        ),
        "origem": getattr(
            audiencia,
            "origem",
            None,
        ),
        "consentimento_origem": getattr(
            audiencia,
            "consentimento_origem",
            None,
        ),
        "status": getattr(
            audiencia,
            "status",
            "pendente",
        ),
        "consentido_em": (
            audiencia.consentido_em.isoformat()
            if (
                audiencia is not None
                and getattr(
                    audiencia,
                    "consentido_em",
                    None,
                )
            )
            else None
        ),
        "revogado_em": (
            audiencia.revogado_em.isoformat()
            if (
                audiencia is not None
                and getattr(
                    audiencia,
                    "revogado_em",
                    None,
                )
            )
            else None
        ),
    }


def serializar_barbearia_saas(barbearia: models.Barbearia) -> dict:
    financeiro = calcular_acesso_financeiro(barbearia)

    plano_ativo_manual = bool(
        getattr(
            barbearia,
            "plano_ativo",
            True,
        )
    )

    acesso_ativo = (
        plano_ativo_manual
        and financeiro["acesso_financeiro_ativo"]
    )

    return {
        "id": barbearia.id,
        "nome": barbearia.nome,
        "slug": barbearia.slug,
                "link_publico": (
            f"agendamento.html?tenant={barbearia.slug}"
        ),
        "link_admin": (
            f"admin.html?tenant={barbearia.slug}"
        ),
        "email": barbearia.email,
        "plano_ativo": plano_ativo_manual,
        "acesso_ativo": acesso_ativo,

        "plano_nome": getattr(
            barbearia,
            "plano_nome",
            "Profissional",
        ),
        "valor_mensal": float(
            getattr(
                barbearia,
                "valor_mensal",
                0.0,
            ) or 0
        ),
        "status_pagamento": getattr(
            barbearia,
            "status_pagamento",
            "em_dia",
        ),
        "vencimento_plano": (
            barbearia.vencimento_plano.isoformat()
            if getattr(barbearia, "vencimento_plano", None)
            else None
        ),
        "dias_tolerancia": int(
            getattr(
                barbearia,
                "dias_tolerancia",
                3,
            ) or 0
        ),
        "ultimo_pagamento_em": (
            barbearia.ultimo_pagamento_em.isoformat()
            if getattr(barbearia, "ultimo_pagamento_em", None)
            else None
        ),

        "pagamento_vencido": financeiro["pagamento_vencido"],
        "dias_em_atraso": financeiro["dias_em_atraso"],
        "gateway_pagamento": barbearia.gateway_pagamento,
        "plano_codigo": barbearia.plano_codigo,
        "plano_periodicidade": barbearia.plano_periodicidade,
        "status_assinatura": barbearia.status_assinatura,
        "stripe_customer_id": barbearia.stripe_customer_id,
        "stripe_subscription_id": barbearia.stripe_subscription_id,
        "stripe_checkout_session_id": barbearia.stripe_checkout_session_id,
        "assinatura_iniciada_em": (
            barbearia.assinatura_iniciada_em.isoformat()
            if barbearia.assinatura_iniciada_em
            else None
        ),
        "assinatura_renova_em": (
            barbearia.assinatura_renova_em.isoformat()
            if barbearia.assinatura_renova_em
            else None
        ),
        "periodo_trial_ate": (
            barbearia.periodo_trial_ate.isoformat()
            if barbearia.periodo_trial_ate
            else None
        ),
        "ultima_cobranca_status": barbearia.ultima_cobranca_status,
    }


def serializar_barbearia(
    barbearia: models.Barbearia,
) -> dict:
    return {
        "id": barbearia.id,
        "nome": barbearia.nome,
        "slug": barbearia.slug,
        "email": barbearia.email,
        "plano_ativo": barbearia.plano_ativo,
    }


def obter_whatsapp_audiencia_empresa(
    barbearia,
) -> str | None:
    whatsapp = str(
        getattr(
            barbearia,
            "whatsapp_comercial",
            None,
        )
        or getattr(
            barbearia,
            "telefone",
            None,
        )
        or ""
    ).strip()

    return whatsapp or None


def sincronizar_audiencia_engenharia_bits(
    db: Session,
    barbearia,
    origem: str = "sincronizacao_tenant",
):
    audiencia = (
        db.query(
            models.AudienciaEngenhariaBits
        )
        .filter(
            models.AudienciaEngenhariaBits.barbearia_id
            == barbearia.id
        )
        .first()
    )

    email = str(
        getattr(
            barbearia,
            "email",
            None,
        )
        or ""
    ).strip().lower() or None

    whatsapp = obter_whatsapp_audiencia_empresa(
        barbearia
    )

    if audiencia is None:
        audiencia = models.AudienciaEngenhariaBits(
            barbearia_id=barbearia.id,
            email=email,
            whatsapp=whatsapp,
            aceita_email=False,
            aceita_whatsapp=False,
            aceita_comunicacoes_produto=False,
            origem=origem,
            status="pendente",
        )

        db.add(audiencia)

    else:
        audiencia.email = email
        audiencia.whatsapp = whatsapp

    db.flush()

    return audiencia


def aplicar_decisao_consentimento_audiencia(
    audiencia,
    *,
    aceita_email: bool,
    aceita_whatsapp: bool,
    aceita_comunicacoes_produto: bool,
    consentimento_origem: str,
):
    tinha_consentimento = any(
        [
            bool(audiencia.aceita_email),
            bool(audiencia.aceita_whatsapp),
            bool(
                audiencia.aceita_comunicacoes_produto
            ),
        ]
    )

    novo_consentimento = any(
        [
            bool(aceita_email),
            bool(aceita_whatsapp),
            bool(
                aceita_comunicacoes_produto
            ),
        ]
    )

    agora = datetime.now(
        UTC
    ).replace(tzinfo=None)

    audiencia.aceita_email = bool(
        aceita_email
    )

    audiencia.aceita_whatsapp = bool(
        aceita_whatsapp
    )

    audiencia.aceita_comunicacoes_produto = bool(
        aceita_comunicacoes_produto
    )

    audiencia.consentimento_origem = (
        str(consentimento_origem)
        .strip()
        .lower()
    )

    if novo_consentimento:
        audiencia.status = "ativo"

        if not tinha_consentimento:
            audiencia.consentido_em = agora

        audiencia.revogado_em = None

    else:
        audiencia.status = "revogado"

        if (
            tinha_consentimento
            or audiencia.revogado_em is None
        ):
            audiencia.revogado_em = agora

    return audiencia


def normalizar_texto_saas(valor):
    return (
        str(valor or "")
        .strip()
        .lower()
    )


def valor_monetario_saas(valor):
    try:
        return float(valor or 0)

    except (TypeError, ValueError):
        return 0.0


def empresa_esta_desativada_saas(barbearia):
    status_assinatura = normalizar_texto_saas(
        barbearia.status_assinatura
    )

    return status_assinatura == "desativada"


def empresa_pagamento_em_dia_saas(barbearia):
    status_pagamento = normalizar_texto_saas(
        barbearia.status_pagamento
    )

    return status_pagamento == "em_dia"


def contar_agendamentos_empresa_saas(
    db: Session,
    barbearia,
):
    inspector = inspect(db.bind)

    for tabela in inspector.get_table_names():
        nome_tabela = tabela.lower()

        if "agend" not in nome_tabela:
            continue

        colunas = {
            coluna["name"]
            for coluna in inspector.get_columns(tabela)
        }

        if "tenant_slug" in colunas:
            total = db.execute(
                text(
                    f'SELECT COUNT(*) FROM "{tabela}" '
                    "WHERE tenant_slug = :tenant_slug"
                ),
                {
                    "tenant_slug": barbearia.slug,
                },
            ).scalar()

            return int(total or 0)

        if "barbearia_slug" in colunas:
            total = db.execute(
                text(
                    f'SELECT COUNT(*) FROM "{tabela}" '
                    "WHERE barbearia_slug = :barbearia_slug"
                ),
                {
                    "barbearia_slug": barbearia.slug,
                },
            ).scalar()

            return int(total or 0)

        if "barbearia_id" in colunas:
            total = db.execute(
                text(
                    f'SELECT COUNT(*) FROM "{tabela}" '
                    "WHERE barbearia_id = :barbearia_id"
                ),
                {
                    "barbearia_id": barbearia.id,
                },
            ).scalar()

            return int(total or 0)

    return 0


def normalizar_plano_publico(plano_codigo: str | None) -> str:
    plano = str(plano_codigo or "teste").strip().lower()

    aliases_legados = {
        "mensal": "essencial",
        "trimestral": "profissional",
        "anual": "empresa",
    }

    plano = aliases_legados.get(plano, plano)

    planos_permitidos = {
        "teste",
        "essencial",
        "profissional",
        "empresa",
    }

    if plano not in planos_permitidos:
        return "teste"

    return plano


@router.post("/public/cadastro")
def cadastrar_empresa_publica(
    dados: CadastroPublicoEmpresa,
    db: Session = Depends(get_db),
):
    email_normalizado = dados.email.strip().lower()
    slug = gerar_slug_unico_empresa(db, dados.nome)
    plano_codigo = normalizar_plano_publico(dados.plano_codigo)

    empresa_existente = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.email == email_normalizado)
        .first()
    )

    if empresa_existente:
        raise HTTPException(
            status_code=409,
            detail="Já existe uma empresa cadastrada com este e-mail.",
        )

    senha_hash = gerar_hash_senha(dados.senha)

    colunas_barbearia = {
        coluna.name
        for coluna in models.Barbearia.__table__.columns
    }

    dados_barbearia = {
        "nome": dados.nome.strip(),
        "nome_publico": dados.nome.strip(),
        "slug": slug,
        "email": email_normalizado,
        "senha_hash": senha_hash,
        "plano_ativo": True,
        "status_assinatura": "trial",
        "status_pagamento": "trial",
        "plano_codigo": plano_codigo,
        "plano_nome": "Teste" if plano_codigo == "teste" else plano_codigo.capitalize(),
        "plano_periodicidade": plano_codigo,
        "telefone": dados.telefone.strip(),
        "whatsapp_comercial": dados.telefone.strip(),
        "responsavel": dados.responsavel.strip(),
        "tipo_negocio": dados.tipo_negocio.strip()
        if dados.tipo_negocio
        else None,
    }

    dados_filtrados = {
        chave: valor
        for chave, valor in dados_barbearia.items()
        if chave in colunas_barbearia
    }

    barbearia = models.Barbearia(**dados_filtrados)

    db.add(barbearia)
    db.commit()
    db.refresh(barbearia)

    garantir_periodo_trial(db, barbearia)
    db.refresh(barbearia)

    sincronizar_audiencia_engenharia_bits(
        db,
        barbearia,
        origem="cadastro_publico",
    )

    db.commit()
    db.refresh(barbearia)

    access_token = criar_token_acesso(
        {
            "sub": barbearia.slug,
            "email": barbearia.email,

            "tenant": barbearia.slug,
            "tenant_slug": barbearia.slug,
            "barbearia_slug": barbearia.slug,
            "slug": barbearia.slug,

            "tenant_id": barbearia.id,
            "barbearia_id": barbearia.id,
            "empresa_id": barbearia.id,

            "role": "tenant_admin",
            "tipo": "tenant_admin",
            "tipo_usuario": "tenant_admin",
            "perfil": "tenant_admin",

            "papel": "gestor",
            "perfil_operacional": "gestor",
            "papel_operacional": "gestor",
            "permissoes": ["*"],
            "tipo_conta": "tenant_admin",
        }
    )

    return {
        "mensagem": "Empresa cadastrada com sucesso.",
        "empresa_id": barbearia.id,
        "tenant_slug": barbearia.slug,
        "nome": barbearia.nome,
        "plano_codigo": plano_codigo,
        "trial_dias": settings.trial_dias_padrao,
        "trial_limite_agendamentos": settings.trial_limite_agendamentos,
        "access_token": access_token,
        "token_type": "bearer",
        "admin_url": f"/frontend/admin.html?tenant={barbearia.slug}",
    }

@router.post("/login")
def login_saas(
    credenciais: RequisicaoLoginSaaS,
):
    if (
        not settings.saas_admin_email
        or not settings.saas_admin_password_hash
    ):
        raise HTTPException(
            status_code=503,
            detail="Painel Mestre ainda não configurado.",
        )

    email_informado = str(
        credenciais.email
    ).strip().lower()

    email_configurado = (
        settings
        .saas_admin_email
        .strip()
        .lower()
    )

    email_valido = secrets.compare_digest(
        email_informado,
        email_configurado,
    )

    senha_valida = verificar_senha(
        credenciais.senha,
        settings.saas_admin_password_hash,
    )

    if not (
        email_valido
        and senha_valida
    ):
        raise HTTPException(
            status_code=401,
            detail="E-mail ou senha incorretos.",
        )

    token = criar_token_acesso(
        {
            "sub": email_configurado,
            "role": "saas_admin",
            "tipo_conta": "saas_admin",
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
    }


@router.get("/audiencia")
def listar_audiencia_engenharia_bits_saas(
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    empresas = (
        db.query(models.Barbearia)
        .order_by(models.Barbearia.id.desc())
        .all()
    )

    audiencias = (
        db.query(
            models.AudienciaEngenhariaBits
        )
        .all()
    )

    audiencia_por_empresa = {
        audiencia.barbearia_id: audiencia
        for audiencia in audiencias
    }

    return [
        serializar_audiencia_engenharia_bits_saas(
            empresa,
            audiencia_por_empresa.get(
                empresa.id
            ),
        )
        for empresa in empresas
    ]


@router.put("/audiencia/{barbearia_id}")
def atualizar_audiencia_engenharia_bits_saas(
    barbearia_id: int,
    dados: AtualizacaoAudienciaEngenhariaBitsSaas,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.id
            == barbearia_id
        )
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa n?o encontrada.",
        )

    audiencia = (
        db.query(
            models.AudienciaEngenhariaBits
        )
        .filter(
            models.AudienciaEngenhariaBits.barbearia_id
            == barbearia.id
        )
        .first()
    )

    if audiencia is None:
        audiencia = (
            sincronizar_audiencia_engenharia_bits(
                db,
                barbearia,
                origem="gestao_saas",
            )
        )

    aplicar_decisao_consentimento_audiencia(
        audiencia,
        aceita_email=dados.aceita_email,
        aceita_whatsapp=dados.aceita_whatsapp,
        aceita_comunicacoes_produto=(
            dados.aceita_comunicacoes_produto
        ),
        consentimento_origem=(
            dados.consentimento_origem
        ),
    )

    db.commit()
    db.refresh(audiencia)

    return {
        "mensagem": (
            "Prefer?ncias de comunica??o "
            "atualizadas com sucesso."
        ),
        "audiencia": (
            serializar_audiencia_engenharia_bits_saas(
                barbearia,
                audiencia,
            )
        ),
    }


@router.get("/barbearias")
def listar_clientes_do_software(
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    clientes = (
        db.query(models.Barbearia)
        .order_by(models.Barbearia.id.desc())
        .all()
    )

    return [
        serializar_barbearia_saas(cliente)
        for cliente in clientes
    ]


@router.put("/barbearias/{barbearia_id}/ativacao")
def atualizar_ativacao_empresa_saas(
    barbearia_id: int,
    dados: AtualizarAtivacaoEmpresaSaas,
    db: Session = Depends(get_db),
    _saas_admin=Depends(obter_saas_admin_logado),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.id == barbearia_id)
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa não encontrada.",
        )


    estado_anterior_assinatura = (
        capturar_estado_assinatura(
            barbearia
        )
    )

    if dados.ativa:
        registrar_decisao_administrativa(barbearia, ativo=True)

        if barbearia.status_assinatura == "desativada":
            barbearia.status_assinatura = "trial"

        if barbearia.status_pagamento == "cancelado":
            barbearia.status_pagamento = "teste"

    else:
        registrar_decisao_administrativa(barbearia, ativo=False)
        barbearia.status_assinatura = "desativada"
        barbearia.status_pagamento = "cancelado"

    tipo_evento_ciclo_vida = (
        "reativacao_manual"
        if dados.ativa
        else "cancelamento_manual"
    )

    registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento=tipo_evento_ciclo_vida,
        origem="saas_master",
        estado_anterior=estado_anterior_assinatura,
        detalhes={
            "acao": (
                "reativar"
                if dados.ativa
                else "desativar"
            ),
            "origem_operacao": "painel_saas",
        },
    )

    db.commit()
    db.refresh(barbearia)

    return {
        "mensagem": (
            "Empresa reativada com sucesso."
            if dados.ativa
            else "Empresa desativada com sucesso."
        ),
        "barbearia": serializar_barbearia_saas(barbearia),
    }


@router.post(
    "/barbearias",
    status_code=201,
)
def registrar_nova_barbearia(
    dados: NovaBarbearia,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    nome = dados.nome.strip()
    slug = dados.slug.strip().lower()
    email = str(dados.email).strip().lower()

    existe = (
        db.query(models.Barbearia)
        .filter(
            or_(
                models.Barbearia.slug == slug,
                models.Barbearia.email == email,
            )
        )
        .first()
    )

    if existe:
        raise HTTPException(
            status_code=409,
            detail="Esse link ou e-mail já estão em uso.",
        )

    nova_barbearia = models.Barbearia(
        nome=nome,
        slug=slug,
        email=email,
        senha_hash=gerar_hash_senha(
            dados.senha
        ),
        plano_ativo=True,
        plano_nome="Teste",
        valor_mensal=0.0,
        status_pagamento="trial",
        vencimento_plano=date.today() + timedelta(days=7),
        dias_tolerancia=3,
        status_assinatura="trial",
        plano_codigo="teste",
        plano_periodicidade="teste",
        gateway_pagamento=None,
    )

    try:
        db.add(nova_barbearia)
        db.commit()
        db.refresh(nova_barbearia)

        garantir_periodo_trial(db, nova_barbearia)
        db.refresh(nova_barbearia)

        sincronizar_audiencia_engenharia_bits(
            db,
            nova_barbearia,
            origem="cadastro_saas_master",
        )

        db.commit()
        db.refresh(nova_barbearia)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Esse link ou e-mail já estão em uso.",
    )

    return serializar_barbearia_saas(
        nova_barbearia
    )


@router.put("/barbearias/{barbearia_id}/status")
def alterar_status_assinatura(
    barbearia_id: int,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(obter_saas_admin_logado),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.id == barbearia_id)
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Cliente não encontrado.",
        )

    registrar_decisao_administrativa(
        barbearia,
        ativo=not bool(barbearia.plano_ativo),
    )

    db.commit()
    db.refresh(barbearia)

    return {
        "mensagem": "Status manual atualizado com sucesso.",
        "barbearia": serializar_barbearia_saas(barbearia),
    }



@router.put("/barbearias/{barbearia_id}/financeiro")
def atualizar_financeiro_barbearia(
    barbearia_id: int,
    dados: AtualizacaoFinanceiraBarbearia,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(obter_saas_admin_logado),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.id == barbearia_id)
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa n?o encontrada.",
        )

    if dados.plano_nome is not None:
        barbearia.plano_nome = dados.plano_nome

    if dados.valor_mensal is not None:
        barbearia.valor_mensal = dados.valor_mensal

    if dados.vencimento_plano:
        try:
            barbearia.vencimento_plano = date.fromisoformat(dados.vencimento_plano)
        except ValueError:
            raise HTTPException(
                status_code=400,
                detail="Data de vencimento inv?lida.",
            )
    elif dados.vencimento_plano is None:
        barbearia.vencimento_plano = None

    if dados.status_pagamento is not None:
        barbearia.status_pagamento = dados.status_pagamento

    if dados.dias_tolerancia is not None:
        barbearia.dias_tolerancia = dados.dias_tolerancia

    db.commit()
    db.refresh(barbearia)

    return {
        "mensagem": "Dados financeiros atualizados com sucesso.",
        "barbearia": serializar_barbearia_saas(barbearia),
    }


@router.put("/barbearias/{barbearia_id}/dados")
def atualizar_dados_barbearia(
    barbearia_id: int,
    dados: AtualizacaoDadosBarbearia,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.id == barbearia_id)
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa não encontrada.",
        )

    novo_nome = None
    novo_slug = None
    novo_email = None

    if dados.nome is not None:
        novo_nome = dados.nome.strip()

        if len(novo_nome) < 2:
            raise HTTPException(
                status_code=422,
                detail="O nome da empresa deve ter pelo menos 2 caracteres.",
            )

    if dados.slug is not None:
        novo_slug = dados.slug.strip().lower()

        if not re.match(
            r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
            novo_slug,
        ):
            raise HTTPException(
                status_code=422,
                detail="Slug inválido. Use apenas letras minúsculas, números e hífens.",
            )

    if dados.email is not None:
        novo_email = str(dados.email).strip().lower()

    validar_slug_email_unicos(
        db=db,
        barbearia_id=barbearia.id,
        slug=novo_slug,
        email=novo_email,
    )

    if novo_nome is not None:
        barbearia.nome = novo_nome

    if novo_slug is not None:
        barbearia.slug = novo_slug

    if novo_email is not None:
        barbearia.email = novo_email

    if dados.plano_ativo is not None:
        registrar_decisao_administrativa(
            barbearia,
            ativo=dados.plano_ativo,
        )

    try:
        sincronizar_audiencia_engenharia_bits(
            db,
            barbearia,
            origem="atualizacao_saas_master",
        )

        db.commit()
        db.refresh(barbearia)

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=409,
            detail="Slug ou e-mail já está em uso.",
        )

    return {
        "mensagem": "Dados da empresa atualizados com sucesso.",
        "barbearia": serializar_barbearia_saas(barbearia),
        "aviso": (
            "Se o slug foi alterado, os links antigos de agendamento podem deixar de funcionar."
        ),
    }


@router.put("/barbearias/{barbearia_id}/senha")
def redefinir_senha_barbearia(
    barbearia_id: int,
    dados: RedefinicaoSenhaBarbearia,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.id == barbearia_id)
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa não encontrada.",
        )

    barbearia.senha_hash = gerar_hash_senha(
        dados.nova_senha
    )

    db.commit()

    return {
        "mensagem": "Senha redefinida com sucesso.",
        "barbearia_id": barbearia.id,
        "slug": barbearia.slug,
        "email": barbearia.email,
    }


@router.get("/barbearias/{barbearia_id}/diagnostico")
def diagnosticar_barbearia(
    barbearia_id: int,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.id == barbearia_id)
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa não encontrada.",
        )

    total_servicos = (
        db.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.barbearia_slug == barbearia.slug
        )
        .count()
    )

    total_profissionais = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.barbearia_slug == barbearia.slug
        )
        .count()
    )

    total_agendamentos = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug == barbearia.slug
        )
        .count()
    )

    configuracao_existe = (
        db.query(models.ConfiguracaoAgenda)
        .filter(
            models.ConfiguracaoAgenda.barbearia_slug == barbearia.slug
        )
        .first()
        is not None
    )

    problemas = []

    if not barbearia.plano_ativo:
        problemas.append(
            "Empresa bloqueada manualmente."
        )

    if total_servicos == 0:
        problemas.append(
            "Nenhum serviço cadastrado."
        )

    if total_profissionais == 0:
        problemas.append(
            "Nenhum profissional cadastrado."
        )

    if not configuracao_existe:
        problemas.append(
            "Configuração de agenda ainda não encontrada."
        )

    return {
        "empresa": serializar_barbearia_saas(barbearia),
        "diagnostico": {
            "configuracao_existe": configuracao_existe,
            "total_servicos": total_servicos,
            "total_profissionais": total_profissionais,
            "total_agendamentos": total_agendamentos,
            "possui_problemas": bool(problemas),
            "problemas": problemas,
        },
    }


@router.delete("/barbearias/{barbearia_id}")
def excluir_empresa_teste_saas(
    barbearia_id: int,
    dados: ExcluirEmpresaTesteSaas,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(obter_saas_admin_logado),
):
    confirmacao_esperada = f"EXCLUIR-{barbearia_id}"

    if dados.confirmacao != confirmacao_esperada:
        raise HTTPException(
            status_code=400,
            detail=(
                "Confirmação inválida. "
                f"Digite exatamente {confirmacao_esperada} para excluir."
            ),
        )

    barbearia = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.id == barbearia_id)
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa não encontrada.",
        )

    status_assinatura = (
        barbearia.status_assinatura
        or ""
    ).strip().lower()

    if status_assinatura != "desativada":
        raise HTTPException(
            status_code=409,
            detail=(
                "Por segurança, somente empresas desativadas podem ser excluídas. "
                "Desative a empresa antes de excluir."
            ),
        )

    tenant_slug = barbearia.slug

    inspector = inspect(db.bind)
    tabela_barbearias = models.Barbearia.__tablename__

    parametros = {
        "barbearia_id": barbearia.id,
        "tenant_slug": tenant_slug,
        "barbearia_slug": tenant_slug,
        "empresa_id": barbearia.id,
        "tenant_id": barbearia.id,
    }

    total_registros_removidos = {}

    for tabela in inspector.get_table_names():
        if tabela == tabela_barbearias:
            continue

        colunas = {
            coluna["name"]
            for coluna in inspector.get_columns(tabela)
        }

        condicoes = []

        if "barbearia_id" in colunas:
            condicoes.append("barbearia_id = :barbearia_id")

        if "tenant_slug" in colunas:
            condicoes.append("tenant_slug = :tenant_slug")

        if "barbearia_slug" in colunas:
            condicoes.append("barbearia_slug = :barbearia_slug")

        if "empresa_id" in colunas:
            condicoes.append("empresa_id = :empresa_id")

        if "tenant_id" in colunas:
            condicoes.append("tenant_id = :tenant_id")

        if not condicoes:
            continue

        where_sql = " OR ".join(condicoes)

        total = db.execute(
            text(
                f'SELECT COUNT(*) FROM "{tabela}" WHERE {where_sql}'
            ),
            parametros,
        ).scalar() or 0

        if total > 0:
            db.execute(
                text(
                    f'DELETE FROM "{tabela}" WHERE {where_sql}'
                ),
                parametros,
            )

            total_registros_removidos[tabela] = int(total)

    db.delete(barbearia)
    db.commit()

    return {
        "mensagem": "Empresa de teste excluída com sucesso.",
        "empresa_id": barbearia_id,
        "tenant_slug": tenant_slug,
        "registros_removidos": total_registros_removidos,
    }


@router.get("/dashboard/metricas")
def obter_metricas_dashboard_saas(
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(obter_saas_admin_logado),
):
    empresas = (
        db.query(models.Barbearia)
        .order_by(models.Barbearia.id.desc())
        .all()
    )

    total_empresas = len(empresas)

    total_desativadas = 0
    total_ativas = 0
    total_em_dia = 0
    total_pendentes = 0
    total_canceladas = 0
    total_trial = 0
    receita_mensal_estimada = 0.0
    total_agendamentos = 0

    uso_planos = {}
    empresas_resumo = []

    for empresa in empresas:
        status_assinatura = normalizar_texto_saas(
            empresa.status_assinatura
        )

        status_pagamento = normalizar_texto_saas(
            empresa.status_pagamento
        )

        empresa_desativada = empresa_esta_desativada_saas(
            empresa
        )

        pagamento_em_dia = empresa_pagamento_em_dia_saas(
            empresa
        )

        if empresa_desativada:
            total_desativadas += 1

        else:
            total_ativas += 1

        if pagamento_em_dia:
            total_em_dia += 1

        if status_pagamento == "pendente":
            total_pendentes += 1

        if status_pagamento == "cancelado":
            total_canceladas += 1

        if status_assinatura in {
            "trial",
            "trialing",
        }:
            total_trial += 1

        plano_codigo = empresa.plano_codigo or "sem_plano"

        uso_planos[plano_codigo] = (
            uso_planos.get(plano_codigo, 0) + 1
        )

        valor_mensal = valor_monetario_saas(
            empresa.valor_mensal
        )

        if (
            pagamento_em_dia
            and not empresa_desativada
            and bool(empresa.plano_ativo)
        ):
            receita_mensal_estimada += valor_mensal

        agendamentos_empresa = contar_agendamentos_empresa_saas(
            db,
            empresa,
        )

        total_agendamentos += agendamentos_empresa

        empresas_resumo.append(
            {
                "id": empresa.id,
                "nome": empresa.nome,
                "slug": empresa.slug,
                "email": empresa.email,
                "plano_codigo": empresa.plano_codigo,
                "plano_periodicidade": empresa.plano_periodicidade,
                "valor_mensal": valor_mensal,
                "plano_ativo": bool(empresa.plano_ativo),
                "status_assinatura": empresa.status_assinatura,
                "status_pagamento": empresa.status_pagamento,
                "empresa_desativada": empresa_desativada,
                "pagamento_em_dia": pagamento_em_dia,
                "agendamentos_total": agendamentos_empresa,
            }
        )

    plano_mais_usado = None

    if uso_planos:
        plano_mais_usado_codigo = max(
            uso_planos,
            key=uso_planos.get,
        )

        plano_mais_usado = {
            "codigo": plano_mais_usado_codigo,
            "total_empresas": uso_planos[plano_mais_usado_codigo],
        }

    return {
        "total_empresas": total_empresas,
        "total_ativas": total_ativas,
        "total_desativadas": total_desativadas,
        "total_em_dia": total_em_dia,
        "total_pendentes": total_pendentes,
        "total_canceladas": total_canceladas,
        "total_trial": total_trial,
        "receita_mensal_estimada": round(
            receita_mensal_estimada,
            2,
        ),
        "total_agendamentos": total_agendamentos,
        "plano_mais_usado": plano_mais_usado,
        "uso_planos": uso_planos,
        "empresas": empresas_resumo,
    }


@router.get("/retencao/risco")
def obter_risco_retencao_saas(
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    empresas = (
        db.query(models.Barbearia)
        .order_by(
            models.Barbearia.id.desc()
        )
        .all()
    )

    resumo = {
        "total": len(empresas),
        "alto": 0,
        "medio": 0,
        "baixo": 0,
        "onboarding": 0,
        "dados_insuficientes": 0,
        "interrompido": 0,
    }

    empresas_risco = []

    for empresa in empresas:
        sinais = coletar_sinais_risco_churn(
            db,
            empresa,
        )

        resultado = avaliar_risco_churn(
            sinais
        )

        classificacao = (
            resultado.classificacao_geral
        )

        if classificacao in resumo:
            resumo[classificacao] += 1

        empresas_risco.append(
            {
                "barbearia_id": empresa.id,
                "nome": empresa.nome,
                "slug": empresa.slug,
                "segmento": resultado.segmento,
                "estado_ciclo": resultado.estado_ciclo,
                "classificacao_geral": (
                    resultado.classificacao_geral
                ),
                "risco_financeiro": (
                    resultado.risco_financeiro
                ),
                "risco_uso": resultado.risco_uso,
                "onboarding": resultado.onboarding,
                "motivos": list(
                    resultado.motivos
                ),
                "sinais": {
                    "plano_ativo": (
                        sinais.plano_ativo
                    ),
                    "status_assinatura": (
                        sinais.status_assinatura
                    ),
                    "status_pagamento": (
                        sinais.status_pagamento
                    ),
                    "total_agendamentos_criados": (
                        sinais.total_agendamentos_criados
                    ),
                    "criados_7d": (
                        sinais.criados_7d
                    ),
                    "criados_30d": (
                        sinais.criados_30d
                    ),
                    "criados_30d_anteriores": (
                        sinais.criados_30d_anteriores
                    ),
                    "dias_sem_criacao": (
                        sinais.dias_sem_criacao
                    ),
                },
            }
        )

    prioridade = {
        "alto": 0,
        "medio": 1,
        "dados_insuficientes": 2,
        "onboarding": 3,
        "baixo": 4,
        "interrompido": 5,
    }

    empresas_risco.sort(
        key=lambda item: (
            prioridade.get(
                item["classificacao_geral"],
                99,
            ),
            item["nome"].lower(),
        )
    )

    return {
        "resumo": resumo,
        "empresas": empresas_risco,
        "criterio": {
            "uso": (
                "Agendamentos por criado_em: "
                "7 dias, 30 dias e janela anterior de 30 dias."
            ),
            "financeiro": (
                "Status atual de pagamento, separado do risco de uso."
            ),
            "trial": (
                "Trial e tratado como onboarding, nao como churn."
            ),
            "historico": (
                "O motor nao inventa churn historico anterior "
                "a instrumentacao do ciclo de vida."
            ),
        },
    }


@router.get("/retencao/metricas-historicas")
def obter_metricas_retencao_historica_saas(
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    referencia = datetime.now(
        UTC
    ).replace(
        tzinfo=None
    )

    metricas = calcular_metricas_retencao_historica(
        db,
        referencia=referencia,
        janela_minima_dias=30,
    )

    return {
        "estado": metricas.estado,
        "referencia_em": (
            metricas.referencia_em.isoformat()
        ),
        "janela_minima_dias": (
            metricas.janela_minima_dias
        ),
        "total_baselines": (
            metricas.total_baselines
        ),
        "baselines_maduras": (
            metricas.baselines_maduras
        ),
        "baselines_em_formacao": (
            metricas.baselines_em_formacao
        ),
        "clientes_coorte_madura": (
            metricas.clientes_coorte_madura
        ),
        "retidos_fim_janela": (
            metricas.retidos_fim_janela
        ),
        "perdas_liquidas": (
            metricas.perdas_liquidas
        ),
        "cancelamentos_observados": (
            metricas.cancelamentos_observados
        ),
        "reativacoes_observadas": (
            metricas.reativacoes_observadas
        ),
        "taxa_retencao_pct": (
            metricas.taxa_retencao_pct
        ),
        "taxa_churn_pct": (
            metricas.taxa_churn_pct
        ),
        "criterio": {
            "janela_minima_dias": 30,
            "trial_incluido_no_churn": False,
            "historico_anterior_inferido": False,
            "percentuais_publicados_apenas_com_coorte_madura": True,
        },
    }


# ==========================================
# FATIA 19D - ACOES DE RECUPERACAO B2B
# ==========================================

STATUS_ACAO_RECUPERACAO_SAAS = {
    "pendente",
    "em_andamento",
    "concluida",
    "sem_sucesso",
}

CANAIS_ACAO_RECUPERACAO_SAAS = {
    "interno",
    "email",
    "whatsapp",
    "telefone",
}


class CriarAcaoRecuperacaoSaas(BaseModel):
    canal: str = Field(
        default="interno",
        max_length=30,
    )

    motivo: str = Field(
        min_length=3,
        max_length=160,
    )

    observacao: str | None = Field(
        default=None,
        max_length=2000,
    )


class AtualizarAcaoRecuperacaoSaas(BaseModel):
    status: str = Field(
        min_length=3,
        max_length=30,
    )

    observacao: str | None = Field(
        default=None,
        max_length=2000,
    )


def serializar_acao_recuperacao_saas(
    acao,
) -> dict:
    return {
        "id": acao.id,
        "barbearia_id": acao.barbearia_id,
        "tenant_slug": acao.tenant_slug,
        "status": acao.status,
        "canal": acao.canal,
        "motivo": acao.motivo,
        "observacao": acao.observacao,
        "criado_por": acao.criado_por,
        "criado_em": (
            acao.criado_em.isoformat()
            if acao.criado_em
            else None
        ),
        "atualizado_em": (
            acao.atualizado_em.isoformat()
            if acao.atualizado_em
            else None
        ),
        "concluido_em": (
            acao.concluido_em.isoformat()
            if acao.concluido_em
            else None
        ),
    }


@router.get("/retencao/recuperacao")
def listar_acoes_recuperacao_saas(
    barbearia_id: int | None = None,
    status: str | None = None,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    consulta = db.query(
        models.AcaoRecuperacaoSaas
    )

    if barbearia_id is not None:
        consulta = consulta.filter(
            models.AcaoRecuperacaoSaas.barbearia_id
            == barbearia_id
        )

    if status:
        status_normalizado = (
            str(status)
            .strip()
            .lower()
        )

        if (
            status_normalizado
            not in STATUS_ACAO_RECUPERACAO_SAAS
        ):
            raise HTTPException(
                status_code=422,
                detail="Status de recuperacao invalido.",
            )

        consulta = consulta.filter(
            models.AcaoRecuperacaoSaas.status
            == status_normalizado
        )

    acoes = (
        consulta
        .order_by(
            models.AcaoRecuperacaoSaas.criado_em.desc(),
            models.AcaoRecuperacaoSaas.id.desc(),
        )
        .all()
    )

    return {
        "total": len(acoes),
        "acoes": [
            serializar_acao_recuperacao_saas(
                acao
            )
            for acao in acoes
        ],
    }


@router.post(
    "/retencao/recuperacao/{barbearia_id}",
    status_code=201,
)
def criar_acao_recuperacao_saas(
    barbearia_id: int,
    dados: CriarAcaoRecuperacaoSaas,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    barbearia = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.id
            == barbearia_id
        )
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa nao encontrada.",
        )

    canal = (
        str(dados.canal)
        .strip()
        .lower()
    )

    if (
        canal
        not in CANAIS_ACAO_RECUPERACAO_SAAS
    ):
        raise HTTPException(
            status_code=422,
            detail="Canal de recuperacao invalido.",
        )

    motivo = (
        str(dados.motivo)
        .strip()
    )

    if len(motivo) < 3:
        raise HTTPException(
            status_code=422,
            detail="Motivo de recuperacao invalido.",
        )

    observacao = (
        str(dados.observacao).strip()
        if dados.observacao
        else None
    )

    acao = models.AcaoRecuperacaoSaas(
        barbearia_id=barbearia.id,
        tenant_slug=barbearia.slug,
        status="pendente",
        canal=canal,
        motivo=motivo,
        observacao=observacao,
        criado_por=(
            str(_usuario_admin).strip()
            if _usuario_admin
            else None
        ),
    )

    db.add(
        acao
    )

    db.commit()

    db.refresh(
        acao
    )

    return {
        "mensagem": (
            "Acao de recuperacao registrada."
        ),
        "acao": (
            serializar_acao_recuperacao_saas(
                acao
            )
        ),
    }


@router.patch(
    "/retencao/recuperacao/{acao_id}"
)
def atualizar_acao_recuperacao_saas(
    acao_id: int,
    dados: AtualizarAcaoRecuperacaoSaas,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    acao = (
        db.query(
            models.AcaoRecuperacaoSaas
        )
        .filter(
            models.AcaoRecuperacaoSaas.id
            == acao_id
        )
        .first()
    )

    if not acao:
        raise HTTPException(
            status_code=404,
            detail="Acao de recuperacao nao encontrada.",
        )

    status_normalizado = (
        str(dados.status)
        .strip()
        .lower()
    )

    if (
        status_normalizado
        not in STATUS_ACAO_RECUPERACAO_SAAS
    ):
        raise HTTPException(
            status_code=422,
            detail="Status de recuperacao invalido.",
        )

    acao.status = (
        status_normalizado
    )

    if dados.observacao is not None:
        acao.observacao = (
            str(dados.observacao)
            .strip()
            or None
        )

    agora = datetime.now(
        UTC
    ).replace(
        tzinfo=None
    )

    acao.atualizado_em = agora

    if (
        status_normalizado
        in {
            "concluida",
            "sem_sucesso",
        }
    ):
        if acao.concluido_em is None:
            acao.concluido_em = agora

    else:
        acao.concluido_em = None

    db.commit()

    db.refresh(
        acao
    )

    return {
        "mensagem": (
            "Acao de recuperacao atualizada."
        ),
        "acao": (
            serializar_acao_recuperacao_saas(
                acao
            )
        ),
    }
