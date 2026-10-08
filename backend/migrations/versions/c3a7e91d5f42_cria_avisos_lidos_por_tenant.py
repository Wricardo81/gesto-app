"""cria avisos lidos por tenant

Revision ID: c3a7e91d5f42
Revises: a91f0c6d42be
Create Date: 2026-10-08
"""

from alembic import op
import sqlalchemy as sa


revision = "c3a7e91d5f42"
down_revision = "a91f0c6d42be"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "avisos_lidos_tenant",
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "aviso_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "tenant_slug",
            sa.String(),
            nullable=False,
        ),
        sa.Column(
            "lido_em",
            sa.DateTime(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["aviso_id"],
            ["avisos_plataforma.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "aviso_id",
            "tenant_slug",
            name="uq_aviso_lido_tenant",
        ),
    )

    op.create_index(
        op.f(
            "ix_avisos_lidos_tenant_id"
        ),
        "avisos_lidos_tenant",
        ["id"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_avisos_lidos_tenant_aviso_id"
        ),
        "avisos_lidos_tenant",
        ["aviso_id"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_avisos_lidos_tenant_tenant_slug"
        ),
        "avisos_lidos_tenant",
        ["tenant_slug"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f(
            "ix_avisos_lidos_tenant_tenant_slug"
        ),
        table_name="avisos_lidos_tenant",
    )

    op.drop_index(
        op.f(
            "ix_avisos_lidos_tenant_aviso_id"
        ),
        table_name="avisos_lidos_tenant",
    )

    op.drop_index(
        op.f(
            "ix_avisos_lidos_tenant_id"
        ),
        table_name="avisos_lidos_tenant",
    )

    op.drop_table(
        "avisos_lidos_tenant"
    )
