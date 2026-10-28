"""Cria controle persistente de eventos Stripe recebidos.

Revision ID: f22a10b2026j
Revises: f22a10b2026i

Migration aditiva, sem alteracao de registros existentes.
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026j"
down_revision = "f22a10b2026i"
branch_labels = None
depends_on = None


TABELA = "eventos_stripe_recebidos"
UQ = "uq_evento_stripe_event_id"


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Migration de eventos Stripe exige PostgreSQL."
        )

    inspector = sa.inspect(bind)

    if inspector.has_table(TABELA, schema="public"):
        raise RuntimeError(
            "Tabela de eventos Stripe ja existe. "
            "Verifique o schema antes de migrar."
        )

    op.create_table(
        TABELA,
        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "stripe_event_id",
            sa.String(200),
            nullable=False,
        ),
        sa.Column(
            "tipo_evento",
            sa.String(120),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(30),
            nullable=False,
            server_default="processando",
        ),
        sa.Column(
            "criado_stripe_em",
            sa.DateTime(),
            nullable=True,
        ),
        sa.Column(
            "recebido_em",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "processado_em",
            sa.DateTime(),
            nullable=True,
        ),
        sa.Column(
            "erro",
            sa.Text(),
            nullable=True,
        ),
        sa.UniqueConstraint(
            "stripe_event_id",
            name=UQ,
        ),
        schema="public",
    )

    for coluna in ("id", "tipo_evento", "status"):
        op.create_index(
            f"ix_{TABELA}_{coluna}",
            TABELA,
            [coluna],
            schema="public",
        )


def downgrade():
    raise RuntimeError(
        "Downgrade destrutivo bloqueado para eventos Stripe. "
        "Exige procedimento controlado."
    )
