"""Cria reservas persistentes de checkout Stripe.

Revision ID: f22a10b2026l
Revises: f22a10b2026k

BITSAGENDA_STRIPE_RESERVA_MIGRATION_V1
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026l"
down_revision = "f22a10b2026k"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "stripe_checkout_reservas",
        sa.Column(
            "id",
            sa.Integer(),
            primary_key=True,
            nullable=False,
        ),
        sa.Column(
            "barbearia_id",
            sa.Integer(),
            sa.ForeignKey("barbearias.id"),
            nullable=False,
        ),
        sa.Column(
            "tentativa_id",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "payload_fingerprint",
            sa.String(length=64),
            nullable=False,
        ),
        sa.Column(
            "estado",
            sa.String(length=24),
            nullable=False,
        ),
        sa.Column(
            "stripe_checkout_session_id",
            sa.String(),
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
        sa.Column(
            "expira_em",
            sa.DateTime(),
            nullable=True,
        ),
        sa.UniqueConstraint(
            "barbearia_id",
            name="uq_stripe_checkout_reserva_barbearia",
        ),
        sa.UniqueConstraint(
            "tentativa_id",
            name="uq_stripe_checkout_reserva_tentativa",
        ),
        sa.UniqueConstraint('stripe_checkout_session_id', name='uq_stripe_checkout_reserva_sessao'),
)


def downgrade():
    op.drop_table("stripe_checkout_reservas")
