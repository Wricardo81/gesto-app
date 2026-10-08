"""cria audiencia da Engenharia de Bits

Revision ID: e2c7a9f4b613
Revises: d4a8f2c71e63
Create Date: 2026-10-08

A audiencia B2B da Engenharia de Bits permanece separada dos
clientes finais dos estabelecimentos.

Os consentimentos de comunicacao iniciam desativados.
Nenhum tenant e inscrito automaticamente em marketing.
"""

from alembic import op
import sqlalchemy as sa


revision = "e2c7a9f4b613"
down_revision = "d4a8f2c71e63"
branch_labels = None
depends_on = None


TABELA = "audiencia_engenharia_bits"


def upgrade():
    op.create_table(
        TABELA,
        sa.Column(
            "id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "barbearia_id",
            sa.Integer(),
            nullable=False,
        ),
        sa.Column(
            "email",
            sa.String(length=320),
            nullable=True,
        ),
        sa.Column(
            "whatsapp",
            sa.String(length=40),
            nullable=True,
        ),
        sa.Column(
            "aceita_email",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "aceita_whatsapp",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "aceita_comunicacoes_produto",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "origem",
            sa.String(length=60),
            nullable=False,
            server_default="cadastro_saas",
        ),
        sa.Column(
            "status",
            sa.String(length=20),
            nullable=False,
            server_default="pendente",
        ),
        sa.Column(
            "consentido_em",
            sa.DateTime(),
            nullable=True,
        ),
        sa.Column(
            "revogado_em",
            sa.DateTime(),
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
        sa.CheckConstraint(
            "status IN ('pendente', 'ativo', 'revogado')",
            name="ck_audiencia_engenharia_bits_status",
        ),
        sa.ForeignKeyConstraint(
            ["barbearia_id"],
            ["barbearias.id"],
            name="fk_audiencia_engenharia_bits_barbearia",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "barbearia_id",
            name="uq_audiencia_engenharia_bits_barbearia",
        ),
    )

    op.create_index(
        op.f("ix_audiencia_engenharia_bits_id"),
        TABELA,
        ["id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_audiencia_engenharia_bits_barbearia_id"),
        TABELA,
        ["barbearia_id"],
        unique=False,
    )

    op.create_index(
        op.f("ix_audiencia_engenharia_bits_email"),
        TABELA,
        ["email"],
        unique=False,
    )

    op.create_index(
        op.f("ix_audiencia_engenharia_bits_whatsapp"),
        TABELA,
        ["whatsapp"],
        unique=False,
    )

    op.create_index(
        op.f("ix_audiencia_engenharia_bits_origem"),
        TABELA,
        ["origem"],
        unique=False,
    )

    op.create_index(
        op.f("ix_audiencia_engenharia_bits_status"),
        TABELA,
        ["status"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f("ix_audiencia_engenharia_bits_status"),
        table_name=TABELA,
    )

    op.drop_index(
        op.f("ix_audiencia_engenharia_bits_origem"),
        table_name=TABELA,
    )

    op.drop_index(
        op.f("ix_audiencia_engenharia_bits_whatsapp"),
        table_name=TABELA,
    )

    op.drop_index(
        op.f("ix_audiencia_engenharia_bits_email"),
        table_name=TABELA,
    )

    op.drop_index(
        op.f("ix_audiencia_engenharia_bits_barbearia_id"),
        table_name=TABELA,
    )

    op.drop_index(
        op.f("ix_audiencia_engenharia_bits_id"),
        table_name=TABELA,
    )

    op.drop_table(TABELA)
