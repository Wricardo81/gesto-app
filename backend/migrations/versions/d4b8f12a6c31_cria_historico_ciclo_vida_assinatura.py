"""cria historico ciclo vida assinatura

Revision ID: d4b8f12a6c31
Revises: c3a7e91d5f42
Create Date: 2026-10-08

"""

from alembic import op
import sqlalchemy as sa


revision = "d4b8f12a6c31"
down_revision = "c3a7e91d5f42"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "eventos_ciclo_vida_assinatura",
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
            "tipo_evento",
            sa.String(length=60),
            nullable=False,
        ),
        sa.Column(
            "origem",
            sa.String(length=60),
            nullable=False,
        ),
        sa.Column(
            "status_assinatura_anterior",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "status_assinatura_novo",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "status_pagamento_anterior",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "status_pagamento_novo",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "plano_codigo_anterior",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "plano_codigo_novo",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "plano_periodicidade_anterior",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "plano_periodicidade_novo",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "plano_ativo_anterior",
            sa.Boolean(),
            nullable=True,
        ),
        sa.Column(
            "plano_ativo_novo",
            sa.Boolean(),
            nullable=True,
        ),
        sa.Column(
            "valor_mensal_anterior",
            sa.Float(),
            nullable=True,
        ),
        sa.Column(
            "valor_mensal_novo",
            sa.Float(),
            nullable=True,
        ),
        sa.Column(
            "referencia_externa",
            sa.String(length=200),
            nullable=True,
        ),
        sa.Column(
            "detalhes",
            sa.Text(),
            nullable=True,
        ),
        sa.Column(
            "ocorrido_em",
            sa.DateTime(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "tipo_evento <> ''",
            name="ck_evento_ciclo_vida_tipo_nao_vazio",
        ),
        sa.ForeignKeyConstraint(
            ["barbearia_id"],
            ["barbearias.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_id"
        ),
        "eventos_ciclo_vida_assinatura",
        ["id"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_barbearia_id"
        ),
        "eventos_ciclo_vida_assinatura",
        ["barbearia_id"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_tenant_slug"
        ),
        "eventos_ciclo_vida_assinatura",
        ["tenant_slug"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_tipo_evento"
        ),
        "eventos_ciclo_vida_assinatura",
        ["tipo_evento"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_origem"
        ),
        "eventos_ciclo_vida_assinatura",
        ["origem"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_referencia_externa"
        ),
        "eventos_ciclo_vida_assinatura",
        ["referencia_externa"],
        unique=False,
    )

    op.create_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_ocorrido_em"
        ),
        "eventos_ciclo_vida_assinatura",
        ["ocorrido_em"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_ocorrido_em"
        ),
        table_name="eventos_ciclo_vida_assinatura",
    )

    op.drop_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_referencia_externa"
        ),
        table_name="eventos_ciclo_vida_assinatura",
    )

    op.drop_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_origem"
        ),
        table_name="eventos_ciclo_vida_assinatura",
    )

    op.drop_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_tipo_evento"
        ),
        table_name="eventos_ciclo_vida_assinatura",
    )

    op.drop_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_tenant_slug"
        ),
        table_name="eventos_ciclo_vida_assinatura",
    )

    op.drop_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_barbearia_id"
        ),
        table_name="eventos_ciclo_vida_assinatura",
    )

    op.drop_index(
        op.f(
            "ix_eventos_ciclo_vida_assinatura_id"
        ),
        table_name="eventos_ciclo_vida_assinatura",
    )

    op.drop_table(
        "eventos_ciclo_vida_assinatura"
    )
