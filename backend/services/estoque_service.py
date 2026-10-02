from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

import models


# ==========================================================
# ESTOQUE_SERVICE_V1
# ==========================================================


class NovoProdutoEstoque(BaseModel):
    nome: str = Field(min_length=1, max_length=160)
    sku: str | None = Field(default=None, max_length=80)
    unidade: str = Field(default="un", min_length=1, max_length=30)
    quantidade_inicial: float = Field(default=0, ge=0)
    estoque_minimo: float = Field(default=0, ge=0)


class NovaMovimentacaoEstoque(BaseModel):
    tipo: Literal["entrada", "saida"]
    quantidade: float = Field(gt=0)
    motivo: str | None = Field(default=None, max_length=255)


def normalizar_texto(
    valor: str | None,
) -> str | None:
    if valor is None:
        return None

    normalizado = valor.strip()

    return normalizado or None


def serializar_produto(
    produto: models.ProdutoEstoque,
) -> dict:
    quantidade = float(
        produto.quantidade_atual or 0
    )

    minimo = float(
        produto.estoque_minimo or 0
    )

    return {
        "id": produto.id,
        "tenant_slug": produto.barbearia_slug,
        "nome": produto.nome,
        "sku": produto.sku,
        "unidade": produto.unidade,
        "quantidade_atual": quantidade,
        "estoque_minimo": minimo,
        "estoque_baixo": (
            produto.ativo
            and quantidade <= minimo
        ),
        "ativo": bool(produto.ativo),
        "criado_em": (
            produto.criado_em.isoformat()
            if produto.criado_em
            else None
        ),
        "atualizado_em": (
            produto.atualizado_em.isoformat()
            if produto.atualizado_em
            else None
        ),
    }


def serializar_movimentacao(
    movimentacao: models.MovimentacaoEstoque,
) -> dict:
    return {
        "id": movimentacao.id,
        "tenant_slug": movimentacao.barbearia_slug,
        "produto_id": movimentacao.produto_id,
        "tipo": movimentacao.tipo,
        "quantidade": float(
            movimentacao.quantidade or 0
        ),
        "saldo_anterior": float(
            movimentacao.saldo_anterior or 0
        ),
        "saldo_atual": float(
            movimentacao.saldo_atual or 0
        ),
        "motivo": movimentacao.motivo,
        "registrado_por": movimentacao.registrado_por,
        "criado_em": (
            movimentacao.criado_em.isoformat()
            if movimentacao.criado_em
            else None
        ),
    }


def criar_produto(
    db: Session,
    tenant_slug: str,
    dados: NovoProdutoEstoque,
    registrado_por: str | None = None,
) -> dict:
    nome = dados.nome.strip()

    existente = (
        db.query(models.ProdutoEstoque)
        .filter(
            models.ProdutoEstoque.barbearia_slug
            == tenant_slug,
            models.ProdutoEstoque.nome
            == nome,
        )
        .first()
    )

    if existente:
        raise ValueError(
            "Ja existe um produto com este nome."
        )

    produto = models.ProdutoEstoque(
        barbearia_slug=tenant_slug,
        nome=nome,
        sku=normalizar_texto(dados.sku),
        unidade=dados.unidade.strip(),
        quantidade_atual=float(
            dados.quantidade_inicial
        ),
        estoque_minimo=float(
            dados.estoque_minimo
        ),
        ativo=True,
    )

    db.add(produto)
    db.flush()

    if dados.quantidade_inicial > 0:
        movimento = models.MovimentacaoEstoque(
            barbearia_slug=tenant_slug,
            produto_id=produto.id,
            tipo="entrada",
            quantidade=float(
                dados.quantidade_inicial
            ),
            saldo_anterior=0.0,
            saldo_atual=float(
                dados.quantidade_inicial
            ),
            motivo="Estoque inicial",
            registrado_por=registrado_por,
        )

        db.add(movimento)

    db.commit()
    db.refresh(produto)

    return serializar_produto(produto)


def listar_produtos(
    db: Session,
    tenant_slug: str,
    somente_ativos: bool = True,
) -> dict:
    consulta = (
        db.query(models.ProdutoEstoque)
        .filter(
            models.ProdutoEstoque.barbearia_slug
            == tenant_slug
        )
    )

    if somente_ativos:
        consulta = consulta.filter(
            models.ProdutoEstoque.ativo.is_(True)
        )

    produtos = (
        consulta
        .order_by(
            models.ProdutoEstoque.nome.asc(),
            models.ProdutoEstoque.id.asc(),
        )
        .all()
    )

    return {
        "tenant_slug": tenant_slug,
        "quantidade": len(produtos),
        "produtos": [
            serializar_produto(produto)
            for produto in produtos
        ],
    }


def obter_produto(
    db: Session,
    tenant_slug: str,
    produto_id: int,
) -> models.ProdutoEstoque | None:
    return (
        db.query(models.ProdutoEstoque)
        .filter(
            models.ProdutoEstoque.id
            == produto_id,
            models.ProdutoEstoque.barbearia_slug
            == tenant_slug,
        )
        .first()
    )


def movimentar_estoque(
    db: Session,
    tenant_slug: str,
    produto_id: int,
    dados: NovaMovimentacaoEstoque,
    registrado_por: str | None = None,
) -> dict:
    produto = obter_produto(
        db=db,
        tenant_slug=tenant_slug,
        produto_id=produto_id,
    )

    if not produto:
        raise LookupError(
            "Produto de estoque nao encontrado."
        )

    if not produto.ativo:
        raise ValueError(
            "Produto de estoque esta inativo."
        )

    saldo_anterior = float(
        produto.quantidade_atual or 0
    )

    quantidade = float(
        dados.quantidade
    )

    if dados.tipo == "entrada":
        saldo_atual = (
            saldo_anterior
            + quantidade
        )
    else:
        saldo_atual = (
            saldo_anterior
            - quantidade
        )

        if saldo_atual < 0:
            raise ValueError(
                "Saida maior que o saldo disponivel."
            )

    produto.quantidade_atual = saldo_atual

    produto.atualizado_em = (
        datetime.now(UTC).replace(
            tzinfo=None
        )
    )

    movimento = models.MovimentacaoEstoque(
        barbearia_slug=tenant_slug,
        produto_id=produto.id,
        tipo=dados.tipo,
        quantidade=quantidade,
        saldo_anterior=saldo_anterior,
        saldo_atual=saldo_atual,
        motivo=normalizar_texto(
            dados.motivo
        ),
        registrado_por=registrado_por,
    )

    db.add(movimento)
    db.commit()

    db.refresh(produto)
    db.refresh(movimento)

    return {
        "produto": serializar_produto(
            produto
        ),
        "movimentacao": serializar_movimentacao(
            movimento
        ),
    }


def listar_movimentacoes(
    db: Session,
    tenant_slug: str,
    produto_id: int | None = None,
) -> dict:
    consulta = (
        db.query(models.MovimentacaoEstoque)
        .filter(
            models.MovimentacaoEstoque.barbearia_slug
            == tenant_slug
        )
    )

    if produto_id is not None:
        produto = obter_produto(
            db=db,
            tenant_slug=tenant_slug,
            produto_id=produto_id,
        )

        if not produto:
            raise LookupError(
                "Produto de estoque nao encontrado."
            )

        consulta = consulta.filter(
            models.MovimentacaoEstoque.produto_id
            == produto_id
        )

    movimentos = (
        consulta
        .order_by(
            models.MovimentacaoEstoque.criado_em.desc(),
            models.MovimentacaoEstoque.id.desc(),
        )
        .all()
    )

    return {
        "tenant_slug": tenant_slug,
        "produto_id": produto_id,
        "quantidade": len(movimentos),
        "movimentacoes": [
            serializar_movimentacao(
                movimento
            )
            for movimento in movimentos
        ],
    }


def listar_alertas_estoque_baixo(
    db: Session,
    tenant_slug: str,
) -> dict:
    produtos = (
        db.query(models.ProdutoEstoque)
        .filter(
            models.ProdutoEstoque.barbearia_slug
            == tenant_slug,
            models.ProdutoEstoque.ativo.is_(True),
            models.ProdutoEstoque.quantidade_atual
            <= models.ProdutoEstoque.estoque_minimo,
        )
        .order_by(
            models.ProdutoEstoque.quantidade_atual.asc(),
            models.ProdutoEstoque.nome.asc(),
        )
        .all()
    )

    return {
        "tenant_slug": tenant_slug,
        "quantidade": len(produtos),
        "produtos": [
            serializar_produto(produto)
            for produto in produtos
        ],
    }
