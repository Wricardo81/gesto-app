"""cria recuperacoes de avaliacoes negativas

Revision ID: b7e91f4c2a63
Revises: a4c7e2f9b631
Create Date: 2026-10-06

Cada avaliacao pode possuir no maximo um fluxo de
recuperacao por tenant.

O status e protegido no banco e aceita:
pendente, em_contato, recuperado e nao_recuperado.
"""

from alembic import op
import sqlalchemy as sa


revision = "b7e91f4c2a63"
down_revision = "a4c7e2f9b631"
branch_labels = None
depends_on = None


TABELA = "recuperacoes_avaliacoes"


def upgrade():
    op.create_table(
        TABELA,

        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "barbearia_slug",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "avaliacao_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
        ),

        sa.Column(
            "iniciado_em",
            sa.DateTime(),
            nullable=True,
        ),

        sa.Column(
            "concluido_em",
            sa.DateTime(),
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

        sa.CheckConstraint(
            "status IN ("
            "'pendente', "
            "'em_contato', "
            "'recuperado', "
            "'nao_recuperado'"
            ")",
            name="ck_recuperacao_avaliacao_status",
        ),

        sa.ForeignKeyConstraint(
            ["avaliacao_id"],
            ["avaliacoes_atendimentos.id"],
            name="fk_recuperacoes_avaliacoes_avaliacao_id",
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint(
            "id",
            name="pk_recuperacoes_avaliacoes",
        ),

        sa.UniqueConstraint(
            "barbearia_slug",
            "avaliacao_id",
            name="uq_recuperacao_avaliacao_tenant_avaliacao",
        ),
    )

    op.create_index(
        "ix_recuperacoes_avaliacoes_id",
        TABELA,
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_recuperacoes_avaliacoes_barbearia_slug",
        TABELA,
        ["barbearia_slug"],
        unique=False,
    )

    op.create_index(
        "ix_recuperacoes_avaliacoes_avaliacao_id",
        TABELA,
        ["avaliacao_id"],
        unique=False,
    )

    op.create_index(
        "ix_recuperacoes_avaliacoes_status",
        TABELA,
        ["status"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_recuperacoes_avaliacoes_status",
        table_name=TABELA,
    )

    op.drop_index(
        "ix_recuperacoes_avaliacoes_avaliacao_id",
        table_name=TABELA,
    )

    op.drop_index(
        "ix_recuperacoes_avaliacoes_barbearia_slug",
        table_name=TABELA,
    )

    op.drop_index(
        "ix_recuperacoes_avaliacoes_id",
        table_name=TABELA,
    )

    op.drop_table(TABELA)
