"""adiciona servico_id aos agendamentos

Revision ID: f3b6c8d1e245
Revises: e8f4a9c3b271
Create Date: 2026-10-04

A coluna e nullable de proposito.

Nao existe backfill automatico por nome porque um servico
novo pode reutilizar o mesmo nome de um servico historico.
Associar esses registros automaticamente criaria uma
proveniencia falsa.
"""

from alembic import op
import sqlalchemy as sa


revision = "f3b6c8d1e245"
down_revision = "e8f4a9c3b271"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "agendamentos",
        sa.Column(
            "servico_id",
            sa.Integer(),
            nullable=True,
        ),
    )

    op.create_foreign_key(
        "fk_agendamentos_servico_id_servicos",
        "agendamentos",
        "servicos",
        ["servico_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_index(
        "ix_agendamentos_servico_id",
        "agendamentos",
        ["servico_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_agendamentos_servico_id",
        table_name="agendamentos",
    )

    op.drop_constraint(
        "fk_agendamentos_servico_id_servicos",
        "agendamentos",
        type_="foreignkey",
    )

    op.drop_column(
        "agendamentos",
        "servico_id",
    )
