"""acoes recuperacao saas

Revision ID: e7f3a92c1d64
Revises: d4b8f12a6c31
Create Date: 2026-10-08
"""

from alembic import op
import sqlalchemy as sa


revision = "e7f3a92c1d64"
down_revision = "d4b8f12a6c31"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "acoes_recuperacao_saas",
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
            "tenant_slug",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
        ),
        sa.Column(
            "canal",
            sa.String(length=30),
            nullable=False,
        ),
        sa.Column(
            "motivo",
            sa.String(length=160),
            nullable=False,
        ),
        sa.Column(
            "observacao",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "criado_por",
            sa.String(length=160),
            nullable=True,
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
        sa.Column(
            "concluido_em",
            sa.DateTime(),
            nullable=True,
        ),
        sa.CheckConstraint(
            "status IN ("
            "'pendente', "
            "'em_andamento', "
            "'concluida', "
            "'sem_sucesso'"
            ")",
            name="ck_acoes_recuperacao_saas_status",
        ),
        sa.CheckConstraint(
            "canal IN ("
            "'interno', "
            "'email', "
            "'whatsapp', "
            "'telefone'"
            ")",
            name="ck_acoes_recuperacao_saas_canal",
        ),
        sa.ForeignKeyConstraint(
            ["barbearia_id"],
            ["barbearias.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "id",
        ),
    )

    op.create_index(
        "ix_acoes_recuperacao_saas_id",
        "acoes_recuperacao_saas",
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_acoes_recuperacao_saas_barbearia_id",
        "acoes_recuperacao_saas",
        ["barbearia_id"],
        unique=False,
    )

    op.create_index(
        "ix_acoes_recuperacao_saas_tenant_slug",
        "acoes_recuperacao_saas",
        ["tenant_slug"],
        unique=False,
    )

    op.create_index(
        "ix_acoes_recuperacao_saas_status",
        "acoes_recuperacao_saas",
        ["status"],
        unique=False,
    )

    op.create_index(
        "ix_acoes_recuperacao_saas_criado_em",
        "acoes_recuperacao_saas",
        ["criado_em"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_acoes_recuperacao_saas_criado_em",
        table_name="acoes_recuperacao_saas",
    )

    op.drop_index(
        "ix_acoes_recuperacao_saas_status",
        table_name="acoes_recuperacao_saas",
    )

    op.drop_index(
        "ix_acoes_recuperacao_saas_tenant_slug",
        table_name="acoes_recuperacao_saas",
    )

    op.drop_index(
        "ix_acoes_recuperacao_saas_barbearia_id",
        table_name="acoes_recuperacao_saas",
    )

    op.drop_index(
        "ix_acoes_recuperacao_saas_id",
        table_name="acoes_recuperacao_saas",
    )

    op.drop_table(
        "acoes_recuperacao_saas"
    )
