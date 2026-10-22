"""Impede nomes duplicados de profissionais por tenant.

Revision ID: f22a10b2026f
Revises: f22a10b2026e

A migration nao corrige, remove ou renomeia dados existentes.
Inconsistencias interrompem a aplicacao para revisao manual.
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026f"
down_revision = "f22a10b2026e"
branch_labels = None
depends_on = None

INDICE = "uq_profissionais_tenant_nome_normalizado"


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Migration de unicidade requer PostgreSQL."
        )

    inspector = sa.inspect(bind)

    if not inspector.has_table("profissionais", schema="public"):
        raise RuntimeError("Tabela profissionais ausente.")

    colunas = {
        coluna["name"]
        for coluna in inspector.get_columns(
            "profissionais", schema="public"
        )
    }

    if not {"id", "barbearia_slug", "nome"} <= colunas:
        raise RuntimeError(
            "Tabela profissionais sem colunas obrigatorias."
        )

    # Mantem a validacao e criacao na mesma transacao.
    # O bloqueio impede insercoes concorrentes durante a verificacao.
    bind.execute(
        sa.text("LOCK TABLE public.profissionais IN SHARE MODE")
    )

    invalidos = bind.execute(sa.text("""
        SELECT COUNT(*)
        FROM public.profissionais
        WHERE nome IS NULL
           OR btrim(nome) = ''
           OR barbearia_slug IS NULL
           OR btrim(barbearia_slug) = ''
    """)).scalar_one()

    if invalidos:
        raise RuntimeError(
            "Existem profissionais com nome ou tenant invalido. "
            "Revise os registros antes de aplicar a migration."
        )

    duplicado = bind.execute(sa.text("""
        SELECT 1
        FROM public.profissionais
        GROUP BY barbearia_slug, lower(btrim(nome))
        HAVING COUNT(*) > 1
        LIMIT 1
    """)).first()

    if duplicado is not None:
        raise RuntimeError(
            "Existem nomes de profissionais duplicados por tenant. "
            "Resolva manualmente antes de aplicar a migration."
        )

    indices = {
        indice["name"]: indice
        for indice in inspector.get_indexes(
            "profissionais", schema="public"
        )
    }

    if INDICE in indices:
        # Nao aceitar silenciosamente um indice de definicao
        # desconhecida como se fosse a restricao esperada.
        definicao = bind.execute(
            sa.text("""
                SELECT pg_get_indexdef(c.oid)
                FROM pg_class AS c
                JOIN pg_namespace AS n
                  ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND c.relname = :indice
            """),
            {"indice": INDICE},
        ).scalar_one_or_none()

        if not definicao:
            raise RuntimeError(
                "Indice existente nao pode ser inspecionado."
            )

        # A existencia do indice precisa ser revisada, pois
        # definicoes diferentes podem ter o mesmo nome.
        raise RuntimeError(
            "Indice ja existente exige verificacao manual: "
            + INDICE
        )

    op.create_index(
        INDICE,
        "profissionais",
        [
            sa.text("barbearia_slug"),
            sa.text("lower(btrim(nome))"),
        ],
        unique=True,
        schema="public",
    )


def downgrade():
    # Nao remover protecao de integridade automaticamente.
    raise RuntimeError(
        "Downgrade automatico bloqueado. "
        "Reversao do indice exige aprovacao supervisionada."
    )
