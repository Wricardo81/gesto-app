"""Cria a tabela de fila de espera.

Revision ID: f22a10b2026i
Revises: f22a10b2026h
"""

from alembic import op
import sqlalchemy as sa

revision = "f22a10b2026i"
down_revision = "f22a10b2026h"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Migration da fila de espera exige PostgreSQL."
        )

    inspector = sa.inspect(bind)

    if inspector.has_table("fila_espera", schema="public"):
        raise RuntimeError(
            "Tabela fila_espera ja existe. "
            "Verifique o estado do banco antes de migrar."
        )

    op.create_table(
        "fila_espera",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("barbearia_slug", sa.String(), nullable=False),
        sa.Column("cliente_nome", sa.String(), nullable=False),
        sa.Column("telefone_cliente", sa.String(), nullable=False),
        sa.Column("servico", sa.String(), nullable=False),
        sa.Column("profissional_preferido", sa.String(), nullable=True),
        sa.Column("data_desejada", sa.Date(), nullable=True),
        sa.Column("periodo_preferido", sa.String(), nullable=True),
        sa.Column(
            "prioridade",
            sa.String(),
            nullable=False,
            server_default="normal",
        ),
        sa.Column(
            "status",
            sa.String(),
            nullable=False,
            server_default="aguardando",
        ),
        sa.Column("observacao", sa.Text(), nullable=True),
        sa.Column(
            "origem",
            sa.String(),
            nullable=False,
            server_default="agenda_publica",
        ),
        sa.Column("chamado_em", sa.DateTime(), nullable=True),
        sa.Column("agendado_em", sa.DateTime(), nullable=True),
        sa.Column("cancelado_em", sa.DateTime(), nullable=True),
        sa.Column("expirado_em", sa.DateTime(), nullable=True),
        sa.Column(
            "criado_em",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "atualizado_em",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        schema="public",
    )

    op.create_index(
        "ix_fila_espera_id",
        "fila_espera",
        ["id"],
        schema="public",
    )

    op.create_index(
        "ix_fila_espera_barbearia_slug",
        "fila_espera",
        ["barbearia_slug"],
        schema="public",
    )


def downgrade():
    raise RuntimeError(
        "Downgrade destrutivo bloqueado. "
        "Exige procedimento controlado."
    )
