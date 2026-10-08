from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import or_, func
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

import models
from database import SessaoLocal
from security import (
    obter_saas_admin_logado,
    validar_tenant_logado,
)


router = APIRouter(
    tags=["Avisos da Plataforma"],
)


TIPOS_AVISO_VALIDOS = {
    "info",
    "atualizacao",
    "promocao",
    "manutencao",
    "instabilidade",
    "financeiro",
    "urgente",
}

PRIORIDADES_AVISO_VALIDAS = {
    "normal",
    "alta",
    "critica",
}


SEGMENTACOES_AUDIENCIA_VALIDAS = {
    "sem_segmentacao",
    "produto",
}



def get_db():
    db = SessaoLocal()

    try:
        yield db

    finally:
        db.close()


class CriacaoAvisoPlataforma(BaseModel):
    titulo: str = Field(
        min_length=3,
        max_length=160,
    )

    mensagem: str = Field(
        min_length=3,
        max_length=3000,
    )

    tipo: str = "info"
    prioridade: str = "normal"
    segmentacao_audiencia: str = "sem_segmentacao"

    tenant_slug: str | None = None

    global_para_todos: bool = True
    fixado: bool = False
    dispensavel: bool = True
    ativo: bool = True

    data_inicio: str | None = None
    data_fim: str | None = None


class AtualizacaoStatusAviso(BaseModel):
    ativo: bool


def converter_data_aviso(
    data_texto: str | None,
) -> date | None:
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


def normalizar_tipo_aviso(tipo: str) -> str:
    tipo_normalizado = str(
        tipo or "info"
    ).strip().lower()

    if tipo_normalizado not in TIPOS_AVISO_VALIDOS:
        raise HTTPException(
            status_code=422,
            detail="Tipo de aviso inválido.",
        )

    return tipo_normalizado


def normalizar_prioridade_aviso(
    prioridade: str,
) -> str:
    prioridade_normalizada = str(
        prioridade or "normal"
    ).strip().lower()

    if (
        prioridade_normalizada
        not in PRIORIDADES_AVISO_VALIDAS
    ):
        raise HTTPException(
            status_code=422,
            detail="Prioridade de aviso invalida.",
        )

    return prioridade_normalizada


def normalizar_segmentacao_audiencia(
    segmentacao: str,
) -> str:
    segmentacao_normalizada = str(
        segmentacao or "sem_segmentacao"
    ).strip().lower()

    if (
        segmentacao_normalizada
        not in SEGMENTACOES_AUDIENCIA_VALIDAS
    ):
        raise HTTPException(
            status_code=422,
            detail="Segmentacao de audiencia invalida.",
        )

    return segmentacao_normalizada


def audiencia_elegivel_para_aviso(
    aviso: models.AvisoPlataforma,
    audiencia: models.AudienciaEngenhariaBits | None,
) -> bool:
    segmentacao = str(
        getattr(
            aviso,
            "segmentacao_audiencia",
            "sem_segmentacao",
        )
        or "sem_segmentacao"
    ).strip().lower()

    if segmentacao == "sem_segmentacao":
        return True

    if segmentacao == "produto":
        return bool(
            audiencia
            and audiencia.status == "ativo"
            and audiencia.aceita_comunicacoes_produto is True
        )

    return False


def obter_audiencia_engenharia_bits_por_tenant(
    db: Session,
    tenant_slug: str,
) -> models.AudienciaEngenhariaBits | None:
    return (
        db.query(models.AudienciaEngenhariaBits)
        .join(
            models.Barbearia,
            models.Barbearia.id
            == models.AudienciaEngenhariaBits.barbearia_id,
        )
        .filter(
            models.Barbearia.slug == tenant_slug
        )
        .first()
    )


def serializar_aviso(
    aviso: models.AvisoPlataforma,
) -> dict:
    return {
        "id": aviso.id,
        "titulo": aviso.titulo,
        "mensagem": aviso.mensagem,
        "tipo": aviso.tipo,
        "prioridade": aviso.prioridade,
        "segmentacao_audiencia": aviso.segmentacao_audiencia,
        "tenant_slug": aviso.tenant_slug,
        "global_para_todos": aviso.global_para_todos,
        "ativo": aviso.ativo,
        "fixado": aviso.fixado,
        "dispensavel": aviso.dispensavel,
        "data_inicio": (
            aviso.data_inicio.isoformat()
            if aviso.data_inicio
            else None
        ),
        "data_fim": (
            aviso.data_fim.isoformat()
            if aviso.data_fim
            else None
        ),
        "criado_em": (
            aviso.criado_em.isoformat()
            if aviso.criado_em
            else None
        ),
    }



def serializar_aviso_admin(
    aviso: models.AvisoPlataforma,
    leitura: models.AvisoLidoTenant | None = None,
) -> dict:
    dados = serializar_aviso(aviso)

    dados["lido"] = leitura is not None

    dados["lido_em"] = (
        leitura.lido_em.isoformat()
        if leitura and leitura.lido_em
        else None
    )

    return dados


@router.get(
    "/api/saas/avisos/metricas"
)
def obter_metricas_avisos_saas(
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    total_comunicados = (
        db.query(
            func.count(
                models.AvisoPlataforma.id
            )
        )
        .scalar()
        or 0
    )

    ativos = (
        db.query(
            func.count(
                models.AvisoPlataforma.id
            )
        )
        .filter(
            models.AvisoPlataforma.ativo
            == True
        )
        .scalar()
        or 0
    )

    inativos = max(
        0,
        total_comunicados - ativos,
    )

    leituras_registradas = (
        db.query(
            func.count(
                models.AvisoLidoTenant.id
            )
        )
        .scalar()
        or 0
    )

    dispensas_registradas = (
        db.query(
            func.count(
                models.AvisoDispensadoTenant.id
            )
        )
        .scalar()
        or 0
    )

    comunicados_com_leitura = (
        db.query(
            func.count(
                func.distinct(
                    models.AvisoLidoTenant.aviso_id
                )
            )
        )
        .scalar()
        or 0
    )

    comunicados_com_dispensa = (
        db.query(
            func.count(
                func.distinct(
                    models.AvisoDispensadoTenant.aviso_id
                )
            )
        )
        .scalar()
        or 0
    )

    por_prioridade = {
        str(prioridade or "normal"): int(total)
        for prioridade, total in (
            db.query(
                models.AvisoPlataforma.prioridade,
                func.count(
                    models.AvisoPlataforma.id
                ),
            )
            .group_by(
                models.AvisoPlataforma.prioridade
            )
            .all()
        )
    }

    por_segmentacao = {
        str(
            segmentacao
            or "sem_segmentacao"
        ): int(total)
        for segmentacao, total in (
            db.query(
                models.AvisoPlataforma.segmentacao_audiencia,
                func.count(
                    models.AvisoPlataforma.id
                ),
            )
            .group_by(
                models.AvisoPlataforma.segmentacao_audiencia
            )
            .all()
        )
    }

    return {
        "total_comunicados": int(
            total_comunicados
        ),
        "ativos": int(ativos),
        "inativos": int(inativos),
        "leituras_registradas": int(
            leituras_registradas
        ),
        "dispensas_registradas": int(
            dispensas_registradas
        ),
        "comunicados_com_leitura": int(
            comunicados_com_leitura
        ),
        "comunicados_com_dispensa": int(
            comunicados_com_dispensa
        ),
        "por_prioridade": {
            "normal": por_prioridade.get(
                "normal",
                0,
            ),
            "alta": por_prioridade.get(
                "alta",
                0,
            ),
            "critica": por_prioridade.get(
                "critica",
                0,
            ),
        },
        "por_segmentacao": {
            "sem_segmentacao":
                por_segmentacao.get(
                    "sem_segmentacao",
                    0,
                ),
            "produto":
                por_segmentacao.get(
                    "produto",
                    0,
                ),
        },
        "taxa_leitura_audiencia": None,
        "taxa_leitura_disponivel": False,
        "taxa_leitura_motivo": (
            "A plataforma ainda nao registra "
            "entrega ou exposicao por tenant."
        ),
    }


@router.get("/api/saas/avisos")
def listar_avisos_saas(
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    avisos = (
        db.query(models.AvisoPlataforma)
        .order_by(
            models.AvisoPlataforma.id.desc()
        )
        .all()
    )

    return [
        serializar_aviso(aviso)
        for aviso in avisos
    ]


@router.post(
    "/api/saas/avisos",
    status_code=201,
)
def criar_aviso_saas(
    dados: CriacaoAvisoPlataforma,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    tipo = normalizar_tipo_aviso(
        dados.tipo
    )

    prioridade = normalizar_prioridade_aviso(
        dados.prioridade
    )

    segmentacao_audiencia = (
        normalizar_segmentacao_audiencia(
            dados.segmentacao_audiencia
        )
    )

    data_inicio = converter_data_aviso(
        dados.data_inicio
    )

    data_fim = converter_data_aviso(
        dados.data_fim
    )

    if (
        data_inicio
        and data_fim
        and data_fim < data_inicio
    ):
        raise HTTPException(
            status_code=422,
            detail="A data final não pode ser anterior à data inicial.",
        )

    tenant_slug = (
        dados.tenant_slug.strip().lower()
        if dados.tenant_slug
        else None
    )

    if not dados.global_para_todos:
        if not tenant_slug:
            raise HTTPException(
                status_code=422,
                detail="Informe o tenant_slug para aviso específico.",
            )

        tenant_existe = (
            db.query(models.Barbearia)
            .filter(
                models.Barbearia.slug == tenant_slug
            )
            .first()
        )

        if not tenant_existe:
            raise HTTPException(
                status_code=404,
                detail="Tenant informado não encontrado.",
            )

    aviso = models.AvisoPlataforma(
        titulo=dados.titulo.strip(),
        mensagem=dados.mensagem.strip(),
        tipo=tipo,
        prioridade=prioridade,
        segmentacao_audiencia=segmentacao_audiencia,
        tenant_slug=tenant_slug,
        global_para_todos=dados.global_para_todos,
        fixado=dados.fixado,
        dispensavel=dados.dispensavel,
        ativo=dados.ativo,
        data_inicio=data_inicio,
        data_fim=data_fim,
    )

    db.add(aviso)
    db.commit()
    db.refresh(aviso)

    return {
        "mensagem": "Aviso criado com sucesso.",
        "aviso": serializar_aviso(aviso),
    }


@router.put("/api/saas/avisos/{aviso_id}/status")
def alterar_status_aviso_saas(
    aviso_id: int,
    dados: AtualizacaoStatusAviso,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    aviso = (
        db.query(models.AvisoPlataforma)
        .filter(
            models.AvisoPlataforma.id == aviso_id
        )
        .first()
    )

    if not aviso:
        raise HTTPException(
            status_code=404,
            detail="Aviso não encontrado.",
        )

    aviso.ativo = dados.ativo

    db.commit()
    db.refresh(aviso)

    return {
        "mensagem": "Status do aviso atualizado com sucesso.",
        "aviso": serializar_aviso(aviso),
    }


@router.get("/api/{tenant_slug}/admin/avisos")
def listar_avisos_admin(
    tenant_slug: str,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        validar_tenant_logado
    ),
):
    hoje = date.today()

    avisos_dispensados = (
        db.query(models.AvisoDispensadoTenant.aviso_id)
        .filter(
            models.AvisoDispensadoTenant.tenant_slug == tenant_slug
        )
        .all()
    )

    ids_dispensados = {
        item[0]
        for item in avisos_dispensados
    }

    avisos = (
        db.query(models.AvisoPlataforma)
        .filter(
            models.AvisoPlataforma.ativo == True,
            or_(
                models.AvisoPlataforma.global_para_todos == True,
                models.AvisoPlataforma.tenant_slug == tenant_slug,
            ),
            or_(
                models.AvisoPlataforma.data_inicio == None,
                models.AvisoPlataforma.data_inicio <= hoje,
            ),
            or_(
                models.AvisoPlataforma.data_fim == None,
                models.AvisoPlataforma.data_fim >= hoje,
            ),
        )
        .order_by(
            models.AvisoPlataforma.fixado.desc(),
            models.AvisoPlataforma.id.desc(),
        )
        .all()
    )

    precisa_validar_audiencia = any(
        (
            aviso.segmentacao_audiencia
            or "sem_segmentacao"
        )
        == "produto"
        for aviso in avisos
    )

    audiencia = (
        obter_audiencia_engenharia_bits_por_tenant(
            db,
            tenant_slug,
        )
        if precisa_validar_audiencia
        else None
    )

    ids_avisos = [
        aviso.id
        for aviso in avisos
    ]

    leituras = []

    if ids_avisos:
        leituras = (
            db.query(models.AvisoLidoTenant)
            .filter(
                models.AvisoLidoTenant.tenant_slug
                == tenant_slug,
                models.AvisoLidoTenant.aviso_id.in_(
                    ids_avisos
                ),
            )
            .all()
        )

    leituras_por_aviso = {
        leitura.aviso_id: leitura
        for leitura in leituras
    }

    return [
        serializar_aviso_admin(
            aviso,
            leituras_por_aviso.get(
                aviso.id
            ),
        )
        for aviso in avisos
        if audiencia_elegivel_para_aviso(
            aviso,
            audiencia,
        )
        and not (
            aviso.dispensavel
            and aviso.id in ids_dispensados
        )
    ]


@router.post(
    "/api/{tenant_slug}/admin/avisos/{aviso_id}/ler"
)
def marcar_aviso_lido_admin(
    tenant_slug: str,
    aviso_id: int,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        validar_tenant_logado
    ),
):
    aviso = (
        db.query(models.AvisoPlataforma)
        .filter(
            models.AvisoPlataforma.id == aviso_id,
            models.AvisoPlataforma.ativo == True,
        )
        .first()
    )

    if not aviso:
        raise HTTPException(
            status_code=404,
            detail="Aviso n?o encontrado.",
        )

    pertence_ao_tenant = (
        aviso.global_para_todos
        or aviso.tenant_slug == tenant_slug
    )

    if not pertence_ao_tenant:
        raise HTTPException(
            status_code=403,
            detail=(
                "Este aviso n?o pertence "
                "a este estabelecimento."
            ),
        )

    hoje = date.today()

    dentro_do_periodo = (
        (
            aviso.data_inicio is None
            or aviso.data_inicio <= hoje
        )
        and (
            aviso.data_fim is None
            or aviso.data_fim >= hoje
        )
    )

    if not dentro_do_periodo:
        raise HTTPException(
            status_code=403,
            detail=(
                "Este aviso n?o est? dispon?vel "
                "neste per?odo."
            ),
        )

    audiencia = None

    if (
        aviso.segmentacao_audiencia
        == "produto"
    ):
        audiencia = (
            obter_audiencia_engenharia_bits_por_tenant(
                db,
                tenant_slug,
            )
        )

    if not audiencia_elegivel_para_aviso(
        aviso,
        audiencia,
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Este aviso nao esta "
                "disponivel para esta audiencia."
            ),
        )

    leitura_existente = (
        db.query(models.AvisoLidoTenant)
        .filter(
            models.AvisoLidoTenant.aviso_id
            == aviso.id,
            models.AvisoLidoTenant.tenant_slug
            == tenant_slug,
        )
        .first()
    )

    if leitura_existente:
        return {
            "mensagem": (
                "Aviso j? estava marcado como lido."
            ),
            "aviso_id": aviso.id,
            "tenant_slug": tenant_slug,
            "lido": True,
            "lido_em": (
                leitura_existente.lido_em.isoformat()
                if leitura_existente.lido_em
                else None
            ),
        }

    leitura = models.AvisoLidoTenant(
        aviso_id=aviso.id,
        tenant_slug=tenant_slug,
        lido_em=datetime.utcnow(),
    )

    db.add(leitura)

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        leitura = (
            db.query(models.AvisoLidoTenant)
            .filter(
                models.AvisoLidoTenant.aviso_id
                == aviso.id,
                models.AvisoLidoTenant.tenant_slug
                == tenant_slug,
            )
            .first()
        )

        if leitura is None:
            raise

    return {
        "mensagem": "Aviso marcado como lido.",
        "aviso_id": aviso.id,
        "tenant_slug": tenant_slug,
        "lido": True,
        "lido_em": (
            leitura.lido_em.isoformat()
            if leitura.lido_em
            else None
        ),
    }


@router.post("/api/{tenant_slug}/admin/avisos/{aviso_id}/dispensar")
def dispensar_aviso_admin(
    tenant_slug: str,
    aviso_id: int,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        validar_tenant_logado
    ),
):
    aviso = (
        db.query(models.AvisoPlataforma)
        .filter(
            models.AvisoPlataforma.id == aviso_id,
            models.AvisoPlataforma.ativo == True,
        )
        .first()
    )

    if not aviso:
        raise HTTPException(
            status_code=404,
            detail="Aviso não encontrado.",
        )

    pertence_ao_tenant = (
        aviso.global_para_todos
        or aviso.tenant_slug == tenant_slug
    )

    if not pertence_ao_tenant:
        raise HTTPException(
            status_code=403,
            detail="Este aviso não pertence a este estabelecimento.",
        )

    audiencia = None

    if (
        aviso.segmentacao_audiencia
        == "produto"
    ):
        audiencia = (
            obter_audiencia_engenharia_bits_por_tenant(
                db,
                tenant_slug,
            )
        )

    if not audiencia_elegivel_para_aviso(
        aviso,
        audiencia,
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Este aviso nao esta disponivel para esta audiencia."
            ),
        )

    if not aviso.dispensavel:
        raise HTTPException(
            status_code=403,
            detail="Este aviso não pode ser dispensado.",
        )

    registro = models.AvisoDispensadoTenant(
        aviso_id=aviso.id,
        tenant_slug=tenant_slug,
    )

    try:
        db.add(registro)
        db.commit()

    except IntegrityError:
        db.rollback()

    return {
        "mensagem": "Aviso dispensado com sucesso.",
        "aviso_id": aviso.id,
        "tenant_slug": tenant_slug,
    }
