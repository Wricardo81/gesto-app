"""Adiciona referencia opcional ao profissional no agendamento.

Revision ID: f22a10b2026g
Revises: f22a10b2026f

Evolucao aditiva:
- preserva o nome historico do profissional;
- nao executa backfill;
- permite NULL para reservas antigas;
- usa ON DELETE SET NULL;
- impede downgrade com IDs preenchidos.
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026g"
down_revision = "f22a10b2026f"
branch_labels = None
depends_on = None

TABELA = "agendamentos"
COLUNA = "profissional_id"
INDICE = "ix_agendamentos_profissional_id"
FK = "fk_agendamentos_profissional_id_profissionais"


def _exigir_postgresql(bind):
    if bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Migration profissional_id requer PostgreSQL."
        )


def _inspecionar(bind):
    inspector = sa.inspect(bind)

    for tabela in (TABELA, "profissionais"):
        if not inspector.has_table(tabela, schema="public"):
            raise RuntimeError(
                "Tabela obrigatoria ausente: " + tabela
            )

    return inspector


def upgrade():
    bind = op.get_bind()
    _exigir_postgresql(bind)

    inspector = _inspecionar(bind)

    existentes = {
        coluna["name"]
        for coluna in inspector.get_columns(
            TABELA, schema="public"
        )
    }

    if COLUNA in existentes:
        raise RuntimeError(
            "Coluna profissional_id ja existe. "
            "Verifique o estado antes de migrar."
        )

    indices = {
        indice["name"]
        for indice in inspector.get_indexes(
            TABELA, schema="public"
        )
    }

    if INDICE in indices:
        raise RuntimeError(
            "Indice profissional_id ja existe."
        )

    fks = {
        fk["name"]
        for fk in inspector.get_foreign_keys(
            TABELA, schema="public"
        )
    }

    if FK in fks:
        raise RuntimeError(
            "Chave estrangeira profissional_id ja existe."
        )

    op.add_column(
        TABELA,
        sa.Column(
            COLUNA,
            sa.Integer(),
            nullable=True,
        ),
        schema="public",
    )

    op.create_foreign_key(
        FK,
        TABELA,
        "profissionais",
        [COLUNA],
        ["id"],
        source_schema="public",
        referent_schema="public",
        ondelete="SET NULL",
    )

    op.create_index(
        INDICE,
        TABELA,
        [COLUNA],
        unique=False,
        schema="public",
    )


def downgrade():
    bind = op.get_bind()
    _exigir_postgresql(bind)

    inspector = _inspecionar(bind)

    colunas = {
        coluna["name"]
        for coluna in inspector.get_columns(
            TABELA, schema="public"
        )
    }

    if COLUNA not in colunas:
        raise RuntimeError(
            "Coluna profissional_id ausente no downgrade."
        )

    preenchidos = bind.execute(
        sa.text("""
            SELECT EXISTS (
                SELECT 1
                FROM public.agendamentos
                WHERE profissional_id IS NOT NULL
            )
        """)
    ).scalar_one()

    if preenchidos:
        raise RuntimeError(
            "Downgrade bloqueado: existem agendamentos "
            "com profissional_id preenchido. "
            "Revisao manual obrigatoria."
        )

    indices = {
        indice["name"]
        for indice in inspector.get_indexes(
            TABELA, schema="public"
        )
    }

    fks = {
        fk["name"]
        for fk in inspector.get_foreign_keys(
            TABELA, schema="public"
        )
    }

    if INDICE not in indices or FK not in fks:
        raise RuntimeError(
            "Indice ou FK ausente. "
            "Downgrade requer revisao manual."
        )

    op.drop_index(
        INDICE,
        table_name=TABELA,
        schema="public",
    )

    op.drop_constraint(
        FK,
        TABELA,
        type_="foreignkey",
        schema="public",
    )

    op.drop_column(
        TABELA,
        COLUNA,
        schema="public",
    )
