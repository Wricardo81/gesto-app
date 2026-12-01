"""Cria tabelas de verificacao OTP de clientes.

Revision ID: b236otp2026a
Revises: f22a10b2026l
"""

from alembic import op
import sqlalchemy as sa


revision = "b236otp2026a"
down_revision = "f22a10b2026l"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "desafios_verificacao_cliente",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("barbearia_slug", sa.String(), nullable=False),
        sa.Column("telefone_cliente", sa.String(), nullable=False),
        sa.Column("desafio_id", sa.String(64), nullable=False),
        sa.Column("codigo_hash", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("expira_em", sa.DateTime(), nullable=False),
        sa.Column("tentativas", sa.Integer(), nullable=False),
        sa.Column("usado_em", sa.DateTime(), nullable=True),
        sa.Column("bloqueado_em", sa.DateTime(), nullable=True),
    )

    op.create_index(
        "ix_desafios_verificacao_cliente_id",
        "desafios_verificacao_cliente",
        ["id"],
    )
    op.create_index(
        "ix_desafios_verificacao_cliente_barbearia_slug",
        "desafios_verificacao_cliente",
        ["barbearia_slug"],
    )
    op.create_index(
        "ix_desafios_verificacao_cliente_telefone_cliente",
        "desafios_verificacao_cliente",
        ["telefone_cliente"],
    )
    op.create_index(
        "ix_desafios_verificacao_cliente_desafio_id",
        "desafios_verificacao_cliente",
        ["desafio_id"],
        unique=True,
    )
    op.create_index(
        "ix_desafios_verificacao_cliente_expira_em",
        "desafios_verificacao_cliente",
        ["expira_em"],
    )

    op.create_table(
        "sessoes_verificadas_cliente",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("barbearia_slug", sa.String(), nullable=False),
        sa.Column("telefone_cliente", sa.String(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("expira_em", sa.DateTime(), nullable=False),
        sa.Column("revogado_em", sa.DateTime(), nullable=True),
    )

    op.create_index(
        "ix_sessoes_verificadas_cliente_id",
        "sessoes_verificadas_cliente",
        ["id"],
    )
    op.create_index(
        "ix_sessoes_verificadas_cliente_barbearia_slug",
        "sessoes_verificadas_cliente",
        ["barbearia_slug"],
    )
    op.create_index(
        "ix_sessoes_verificadas_cliente_telefone_cliente",
        "sessoes_verificadas_cliente",
        ["telefone_cliente"],
    )
    op.create_index(
        "ix_sessoes_verificadas_cliente_token_hash",
        "sessoes_verificadas_cliente",
        ["token_hash"],
        unique=True,
    )
    op.create_index(
        "ix_sessoes_verificadas_cliente_expira_em",
        "sessoes_verificadas_cliente",
        ["expira_em"],
    )


def downgrade():
    op.drop_table("sessoes_verificadas_cliente")
    op.drop_table("desafios_verificacao_cliente")
