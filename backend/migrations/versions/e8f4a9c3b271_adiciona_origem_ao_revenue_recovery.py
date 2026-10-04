"""adiciona origem ao revenue recovery

Revision ID: e8f4a9c3b271
Revises: d4a71c9e6201
Create Date: 2026-10-04
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "e8f4a9c3b271"
down_revision: Union[str, None] = "d4a71c9e6201"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "agendamentos",
        sa.Column(
            "agendamento_origem_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_agendamentos_agendamento_origem_id",
        "agendamentos",
        "agendamentos",
        ["agendamento_origem_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_unique_constraint(
        "uq_agendamentos_agendamento_origem_id",
        "agendamentos",
        ["agendamento_origem_id"],
    )

    op.create_index(
        "ix_agendamentos_agendamento_origem_id",
        "agendamentos",
        ["agendamento_origem_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_agendamentos_agendamento_origem_id",
        table_name="agendamentos",
    )

    op.drop_constraint(
        "uq_agendamentos_agendamento_origem_id",
        "agendamentos",
        type_="unique",
    )

    op.drop_constraint(
        "fk_agendamentos_agendamento_origem_id",
        "agendamentos",
        type_="foreignkey",
    )

    op.drop_column(
        "agendamentos",
        "agendamento_origem_id",
    )
