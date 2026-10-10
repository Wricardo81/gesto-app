"""cria outbox push

Revision ID: c8b1e2f4a901
Revises: f84c2d19a731
Create Date: 2026-10-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c8b1e2f4a901"
down_revision: Union[str, Sequence[str], None] = (
    "f84c2d19a731"
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "outbox_push",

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
            "chave_idempotencia",
            sa.String(length=240),
            nullable=False,
        ),

        sa.Column(
            "evento",
            sa.String(length=80),
            nullable=False,
        ),

        sa.Column(
            "agendamento_id",
            sa.Integer(),
            nullable=True,
        ),

        sa.Column(
            "payload",
            sa.Text(),
            nullable=False,
        ),

        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default="pendente",
        ),

        sa.Column(
            "tentativas",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),

        sa.Column(
            "ultimo_erro",
            sa.Text(),
            nullable=True,
        ),

        sa.Column(
            "criado_em",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),

        sa.Column(
            "atualizado_em",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),

        sa.Column(
            "enviado_em",
            sa.DateTime(),
            nullable=True,
        ),

        sa.Column(
            "processando_desde",
            sa.DateTime(),
            nullable=True,
        ),

        sa.Column(
            "proxima_tentativa_em",
            sa.DateTime(),
            nullable=True,
        ),

        sa.PrimaryKeyConstraint(
            "id"
        ),

        sa.UniqueConstraint(
            "barbearia_slug",
            "chave_idempotencia",
            name="uq_outbox_push_tenant_chave",
        ),
    )

    op.create_index(
        "ix_outbox_push_barbearia_slug",
        "outbox_push",
        ["barbearia_slug"],
        unique=False,
    )

    op.create_index(
        "ix_outbox_push_chave_idempotencia",
        "outbox_push",
        ["chave_idempotencia"],
        unique=False,
    )

    op.create_index(
        "ix_outbox_push_evento",
        "outbox_push",
        ["evento"],
        unique=False,
    )

    op.create_index(
        "ix_outbox_push_agendamento_id",
        "outbox_push",
        ["agendamento_id"],
        unique=False,
    )

    op.create_index(
        "ix_outbox_push_status",
        "outbox_push",
        ["status"],
        unique=False,
    )

    op.create_index(
        "ix_outbox_push_processando_desde",
        "outbox_push",
        ["processando_desde"],
        unique=False,
    )

    op.create_index(
        "ix_outbox_push_proxima_tentativa_em",
        "outbox_push",
        ["proxima_tentativa_em"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_outbox_push_proxima_tentativa_em",
        table_name="outbox_push",
    )

    op.drop_index(
        "ix_outbox_push_processando_desde",
        table_name="outbox_push",
    )

    op.drop_index(
        "ix_outbox_push_status",
        table_name="outbox_push",
    )

    op.drop_index(
        "ix_outbox_push_agendamento_id",
        table_name="outbox_push",
    )

    op.drop_index(
        "ix_outbox_push_evento",
        table_name="outbox_push",
    )

    op.drop_index(
        "ix_outbox_push_chave_idempotencia",
        table_name="outbox_push",
    )

    op.drop_index(
        "ix_outbox_push_barbearia_slug",
        table_name="outbox_push",
    )

    op.drop_table(
        "outbox_push"
    )
