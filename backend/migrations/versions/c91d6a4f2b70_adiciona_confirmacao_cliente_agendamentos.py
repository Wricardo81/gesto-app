"""adiciona confirmacao ativa do cliente aos agendamentos

Revision ID: c91d6a4f2b70
Revises: b7e91f4c2a63
Create Date: 2026-10-06

A confirmacao ativa do cliente e mantida separada do
status operacional do agendamento.

confirmado_cliente_em registra quando houve confirmacao.
confirmacao_cliente_origem registra a origem da acao,
como publico ou whatsapp.
"""

from alembic import op
import sqlalchemy as sa


revision = "c91d6a4f2b70"
down_revision = "b7e91f4c2a63"
branch_labels = None
depends_on = None


TABELA = "agendamentos"


def upgrade():
    op.add_column(
        TABELA,
        sa.Column(
            "confirmado_cliente_em",
            sa.DateTime(),
            nullable=True,
        ),
    )

    op.add_column(
        TABELA,
        sa.Column(
            "confirmacao_cliente_origem",
            sa.String(length=30),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column(
        TABELA,
        "confirmacao_cliente_origem",
    )

    op.drop_column(
        TABELA,
        "confirmado_cliente_em",
    )
