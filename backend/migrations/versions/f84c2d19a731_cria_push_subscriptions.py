"""cria push subscriptions

Revision ID: f84c2d19a731
Revises: e7f3a92c1d64
Create Date: 2026-10-10
"""

from alembic import op
import sqlalchemy as sa


revision = "f84c2d19a731"
down_revision = "e7f3a92c1d64"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "push_subscriptions",
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "barbearia_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "endpoint",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "p256dh",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "auth",
            sa.Text(),
            nullable=False,
        ),
        sa.Column(
            "contexto",
            sa.String(length=20),
            nullable=False,
        ),
        sa.Column(
            "user_agent",
            sa.String(length=500),
            nullable=True,
        ),
        sa.Column(
            "ativo",
            sa.Boolean(),
            nullable=False,
        ),
        sa.Column(
            "criado_em",
            sa.DateTime(),
            nullable=False,
        ),
        sa.Column(
            "atualizado_em",
            sa.DateTime(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "contexto IN ('admin', 'cliente', 'saas')",
            name="ck_push_subscriptions_contexto",
        ),
        sa.ForeignKeyConstraint(
            ["barbearia_id"],
            ["barbearias.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
        ),
        sa.UniqueConstraint(
            "endpoint",
            name="uq_push_subscriptions_endpoint",
        ),
    )

    op.create_index(
        "ix_push_subscriptions_id",
        "push_subscriptions",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_push_subscriptions_barbearia_id",
        "push_subscriptions",
        ["barbearia_id"],
        unique=False,
    )

    op.create_index(
        "ix_push_subscriptions_contexto",
        "push_subscriptions",
        ["contexto"],
        unique=False,
    )

    op.create_index(
        "ix_push_subscriptions_ativo",
        "push_subscriptions",
        ["ativo"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_push_subscriptions_ativo",
        table_name="push_subscriptions",
    )

    op.drop_index(
        "ix_push_subscriptions_contexto",
        table_name="push_subscriptions",
    )

    op.drop_index(
        "ix_push_subscriptions_barbearia_id",
        table_name="push_subscriptions",
    )

    op.drop_index(
        "ix_push_subscriptions_id",
        table_name="push_subscriptions",
    )

    op.drop_table(
        "push_subscriptions"
    )
