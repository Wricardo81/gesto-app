"""Adiciona controle administrativo independente em barbearias.

Registros existentes permanecem NULL para classificacao legada.
Nenhuma empresa e reativada automaticamente.

Revision ID: f22a10b2026k
Revises: f22a10b2026j
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026k"
down_revision = "f22a10b2026j"
branch_labels = None
depends_on = None


TABELA = "barbearias"
COLUNA = "acesso_bloqueado_admin"


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Migration de bloqueio administrativo exige PostgreSQL."
        )

    inspector = sa.inspect(bind)

    if not inspector.has_table(TABELA, schema="public"):
        raise RuntimeError(
            "Tabela public.barbearias nao encontrada."
        )

    colunas = {
        coluna["name"]
        for coluna in inspector.get_columns(
            TABELA,
            schema="public",
        )
    }

    if COLUNA in colunas:
        raise RuntimeError(
            "Coluna administrativa ja existe. "
            "Verifique a revisao aplicada antes de migrar."
        )

    op.add_column(
        TABELA,
        sa.Column(
            COLUNA,
            sa.Boolean(),
            nullable=True,
        ),
        schema="public",
    )


def downgrade():
    raise RuntimeError(
        "Downgrade do controle administrativo bloqueado. "
        "Exige procedimento controlado para preservar bloqueios."
    )
