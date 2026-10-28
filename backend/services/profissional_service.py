from datetime import date

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy import func
from sqlalchemy import and_, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from repositories import profissional_repository


class NovoProfissional(BaseModel):
    nome: str


class AtualizarComissaoProfissional(BaseModel):
    comissao_tipo: str = "nenhuma"
    comissao_valor: float = 0


def serializar_profissional(profissional: models.Profissional) -> dict:
    return {
        "id": profissional.id,
        "nome": profissional.nome,
        "comissao_tipo": profissional.comissao_tipo or "nenhuma",
        "comissao_valor": float(profissional.comissao_valor or 0),
    }


def cadastrar_novo_profissional(
    db: Session,
    tenant_slug: str,
    dados: NovoProfissional,
):
    nome = str(dados.nome or "").strip()

    if not nome:
        raise HTTPException(
            status_code=422,
            detail="Informe o nome do profissional.",
        )

    empresa = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.slug == tenant_slug)
        .with_for_update()
        .first()
    )

    if empresa is None:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado.",
        )

    plano_codigo = str(
        empresa.plano_codigo or ""
    ).strip().lower()

    # Mesma equivalencia historica usada no catalogo de planos.
    aliases_legados = {
        "mensal": "essencial",
        "trimestral": "profissional",
        "anual": "empresa",
    }

    plano_codigo = aliases_legados.get(
        plano_codigo,
        plano_codigo,
    )

    limites_profissionais = {
        "essencial": 2,
        "profissional": 8,
        "teste": 2,
    }

    # Codigos reconhecidos pelo catalogo e por fluxos
    # historicos. Apenas "empresa" possui ausencia
    # intencional de limite numerico nesta validacao.
    planos_reconhecidos = {
        "essencial",
        "profissional",
        "empresa",
        "teste",
        "mensal",
        "trimestral",
        "anual",
    }

    if plano_codigo not in planos_reconhecidos:
        raise HTTPException(
            status_code=403,
            detail={
                "codigo": "PLANO_INVALIDO",
                "mensagem": (
                    "Plano de assinatura nao reconhecido. "
                    "Contate o suporte."
                ),
                "plano": plano_codigo,
            },
        )

    limite_profissionais = limites_profissionais.get(
        plano_codigo
    )

    if limite_profissionais is not None:
        quantidade_profissionais = (
            db.query(func.count(models.Profissional.id))
            .filter(
                models.Profissional.barbearia_slug == tenant_slug
            )
            .scalar()
            or 0
        )

        if quantidade_profissionais >= limite_profissionais:
            raise HTTPException(
                status_code=403,
                detail={
                    "codigo": "LIMITE_PROFISSIONAIS_PLANO",
                    "mensagem": (
                        f"O plano {plano_codigo.capitalize()} "
                        f"permite ate {limite_profissionais} profissionais."
                    ),
                    "plano": plano_codigo,
                    "limite": limite_profissionais,
                    "utilizado": quantidade_profissionais,
                },
            )

    nome_normalizado = nome.lower()

    profissional_existente = (
        db.query(models.Profissional.id)
        .filter(
            models.Profissional.barbearia_slug == tenant_slug,
            func.lower(
                func.trim(models.Profissional.nome)
            ) == nome_normalizado,
        )
        .first()
    )

    if profissional_existente:
        raise HTTPException(
            status_code=409,
            detail=(
                "Ja existe um profissional com este "
                "nome neste estabelecimento."
            ),
        )

    profissional = models.Profissional(
        barbearia_slug=tenant_slug,
        nome=nome,
        comissao_tipo="nenhuma",
        comissao_valor=0,
    )

    try:
        db.add(profissional)
        db.commit()
    except IntegrityError as erro:
        db.rollback()

        codigo = getattr(erro.orig, "sqlstate", None)
        diagnostico = getattr(erro.orig, "diag", None)
        restricao = getattr(
            diagnostico,
            "constraint_name",
            None,
        )

        if (
            codigo == "23505"
            and restricao
            == "uq_profissionais_tenant_nome_normalizado"
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Ja existe um profissional com este "
                    "nome neste estabelecimento."
                ),
            ) from erro

        raise

    db.refresh(profissional)

    return serializar_profissional(profissional)


def listar_profissionais(db: Session, tenant_slug: str):
    profissionais = profissional_repository.buscar_profissionais_por_tenant(
        db,
        tenant_slug,
    )

    return [
        serializar_profissional(profissional)
        for profissional in profissionais
    ]


def deletar_profissional(
    db: Session,
    prof_id: int,
    tenant_slug: str,
):
    profissional = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.id == prof_id,
            models.Profissional.barbearia_slug == tenant_slug,
        )
        .with_for_update()
        .first()
    )

    if not profissional:
        return False

    # Reservas novas usam a identidade do profissional por ID.
    # Historicas sem ID continuam protegidas pelo nome.
    # O filtro do tenant evita interferencia entre empresas.
    existe_reserva_ativa = (
        db.query(models.Agendamento.id)
        .filter(
            models.Agendamento.barbearia_slug == tenant_slug,
            or_(
                models.Agendamento.profissional_id == prof_id,
                and_(
                    models.Agendamento.profissional_id.is_(None),
                    models.Agendamento.profissional == profissional.nome,
                ),
            ),
            models.Agendamento.data >= date.today(),
            models.Agendamento.status != "cancelado",
        )
        .first()
        is not None
    )

    if existe_reserva_ativa:
        raise HTTPException(
            status_code=409,
            detail=(
                "Nao e possivel excluir este profissional "
                "enquanto existirem agendamentos ativos "
                "de hoje ou de datas futuras."
            ),
        )

    (
        db.query(models.ServicoProfissional)
        .filter(
            models.ServicoProfissional.barbearia_slug == tenant_slug,
            models.ServicoProfissional.profissional_id == prof_id,
        )
        .delete(synchronize_session=False)
    )

    db.delete(profissional)
    db.commit()

    return True


def atualizar_comissao_profissional(
    db: Session,
    tenant_slug: str,
    prof_id: int,
    dados: AtualizarComissaoProfissional,
):
    profissional = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.id == prof_id,
            models.Profissional.barbearia_slug == tenant_slug,
        )
        .first()
    )

    if not profissional:
        return None

    tipo = str(dados.comissao_tipo or "nenhuma").strip().lower()
    valor = float(dados.comissao_valor or 0)

    tipos_validos = {
        "nenhuma",
        "percentual",
        "valor_fixo",
    }

    if tipo not in tipos_validos:
        tipo = "nenhuma"

    if tipo == "nenhuma":
        valor = 0

    if valor < 0:
        valor = 0

    profissional.comissao_tipo = tipo
    profissional.comissao_valor = valor

    db.commit()
    db.refresh(profissional)

    return serializar_profissional(profissional)
