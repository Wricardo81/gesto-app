"""cria avaliacoes de atendimentos

Revision ID: a4c7e2f9b631
Revises: f3b6c8d1e245
Create Date: 2026-10-06

Cada atendimento pode receber no maximo uma avaliacao
por tenant.

A nota e protegida tanto pela aplicacao quanto pelo banco,
aceitando somente valores de 1 a 5.
"""

from alembic import op
import sqlalchemy as sa


revision = "a4c7e2f9b631"
down_revision = "f3b6c8d1e245"
branch_labels = None
depends_on = None


TABELA = "avaliacoes_atendimentos"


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
            "agendamento_id",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "nota",
            sa.Integer(),
            nullable=False,
        ),

        sa.Column(
            "comentario",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "criado_em",
            sa.DateTime(),
            nullable=False,
        ),

        sa.CheckConstraint(
            "nota >= 1 AND nota <= 5",
            name="ck_avaliacao_atendimento_nota_1_5",
        ),

        sa.ForeignKeyConstraint(
            ["agendamento_id"],
            ["agendamentos.id"],
            name="fk_avaliacoes_atendimentos_agendamento_id",
            ondelete="CASCADE",
        ),

        sa.PrimaryKeyConstraint(
            "id",
            name="pk_avaliacoes_atendimentos",
        ),

        sa.UniqueConstraint(
            "barbearia_slug",
            "agendamento_id",
            name="uq_avaliacao_atendimento_tenant_agendamento",
        ),
    )

    op.create_index(
        "ix_avaliacoes_atendimentos_id",
        TABELA,
        ["id"],
        unique=False,
    )

    op.create_index(
        "ix_avaliacoes_atendimentos_barbearia_slug",
        TABELA,
        ["barbearia_slug"],
        unique=False,
    )

    op.create_index(
        "ix_avaliacoes_atendimentos_agendamento_id",
        TABELA,
        ["agendamento_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_avaliacoes_atendimentos_agendamento_id",
        table_name=TABELA,
    )

    op.drop_index(
        "ix_avaliacoes_atendimentos_barbearia_slug",
        table_name=TABELA,
    )

    op.drop_index(
        "ix_avaliacoes_atendimentos_id",
        table_name=TABELA,
    )

    op.drop_table(TABELA)
