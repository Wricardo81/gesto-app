"""adiciona confirmacao solicitada aos agendamentos

Revision ID: d4a8f2c71e63
Revises: c91d6a4f2b70
Create Date: 2026-10-08
"""

from alembic import op
import sqlalchemy as sa


revision = "d4a8f2c71e63"
down_revision = "c91d6a4f2b70"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "agendamentos",
        sa.Column(
            "confirmacao_solicitada_em",
            sa.DateTime(),
            nullable=True,
        ),
    )


def downgrade():
    op.drop_column(
        "agendamentos",
        "confirmacao_solicitada_em",
    )
