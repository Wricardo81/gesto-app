from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

import models
from repositories import servico_repository


class NovoServico(BaseModel):
    nome: str
    preco: float
    duracao: int


class AtualizarServico(BaseModel):
    nome: str
    preco: float
    duracao: int


def normalizar_dados_servico(
    nome: str,
    preco: float,
    duracao: int,
) -> tuple[str, float, int]:
    nome_limpo = str(nome or "").strip()
    preco_limpo = float(preco or 0)
    duracao_limpa = int(duracao or 0)

    if not nome_limpo:
        raise HTTPException(
            status_code=422,
            detail="Informe o nome do servico.",
        )

    if preco_limpo <= 0:
        raise HTTPException(
            status_code=422,
            detail="Informe um preco positivo.",
        )

    if duracao_limpa <= 0:
        raise HTTPException(
            status_code=422,
            detail="Informe uma duracao valida.",
        )

    return (
        nome_limpo,
        preco_limpo,
        duracao_limpa,
    )


def serializar_servico(
    servico: models.ServicoBarbearia,
) -> dict:
    return {
        "id": servico.id,
        "barbearia_slug": servico.barbearia_slug,
        "nome": servico.nome,
        "preco": float(servico.preco or 0),
        "duracao": int(servico.duracao or 0),
    }


def cadastrar_novo_servico(
    db: Session,
    tenant_slug: str,
    dados: NovoServico,
):
    nome, preco, duracao = normalizar_dados_servico(
        dados.nome,
        dados.preco,
        dados.duracao,
    )

    novo_servico = models.ServicoBarbearia(
        barbearia_slug=tenant_slug,
        nome=nome,
        preco=preco,
        duracao=duracao,
    )

    criado = servico_repository.criar_servico(
        db,
        novo_servico,
    )

    return serializar_servico(criado)


def listar_servicos(
    db: Session,
    tenant_slug: str,
):
    return servico_repository.buscar_servicos_por_tenant(
        db,
        tenant_slug,
    )


def existe_agendamento_confirmado_servico_id(
    db: Session,
    tenant_slug: str,
    servico_id: int,
) -> bool:
    return (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug,
            models.Agendamento.servico_id
            == servico_id,
            models.Agendamento.status
            == "confirmado",
        )
        .first()
        is not None
    )

def atualizar_servico(
    db: Session,
    tenant_slug: str,
    servico_id: int,
    dados: AtualizarServico,
):
    servico = servico_repository.buscar_servico_por_id(
        db,
        servico_id,
        tenant_slug,
    )

    if not servico:
        raise HTTPException(
            status_code=404,
            detail="Servico nao encontrado.",
        )

    nome, preco, duracao = normalizar_dados_servico(
        dados.nome,
        dados.preco,
        dados.duracao,
    )

    possui_confirmado = (
        existe_agendamento_confirmado_servico_id(
            db,
            tenant_slug,
            servico.id,
        )
    )

    nome_alterado = nome != servico.nome
    duracao_alterada = duracao != int(
        servico.duracao or 0
    )

    if (
        possui_confirmado
        and (nome_alterado or duracao_alterada)
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Este servico possui agendamentos "
                "confirmados. Enquanto houver "
                "atendimentos confirmados, altere "
                "apenas o preco."
            ),
        )

    servico.nome = nome
    servico.preco = preco
    servico.duracao = duracao

    atualizado = servico_repository.salvar_servico(
        db,
        servico,
    )

    return serializar_servico(atualizado)


def deletar_servico(
    db: Session,
    servico_id: int,
    tenant_slug: str,
):
    servico = servico_repository.buscar_servico_por_id(
        db,
        servico_id,
        tenant_slug,
    )

    if not servico:
        raise HTTPException(
            status_code=404,
            detail="Servico nao encontrado.",
        )

    if existe_agendamento_confirmado_servico_id(
            db,
            tenant_slug,
            servico.id,
        ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Nao e possivel excluir este servico "
                "enquanto existirem agendamentos "
                "confirmados vinculados a ele."
            ),
        )

    servico_repository.remover_servico(
        db,
        servico,
        tenant_slug,
    )

    return {
        "mensagem": "Servico removido!",
        "id": servico_id,
    }
