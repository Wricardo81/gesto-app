"""adiciona origem do consentimento da audiencia

Revision ID: f6b2d8c41a75
Revises: e2c7a9f4b613
Create Date: 2026-10-08

Registra a origem da autorizacao de comunicacao para
permitir auditoria sem confundir origem cadastral da
audiencia com origem do consentimento.
"""

from alembic import op
import sqlalchemy as sa


revision = "f6b2d8c41a75"
down_revision = "e2c7a9f4b613"
branch_labels = None
depends_on = None


TABELA = "audiencia_engenharia_bits"
COLUNA = "consentimento_origem"


def upgrade():
    op.add_column(
        TABELA,
        sa.Column(
            COLUNA,
            sa.String(length=60),
            nullable=True,
        ),
    )

    op.create_index(
        op.f(
            "ix_audiencia_engenharia_bits_"
            "consentimento_origem"
        ),
        TABELA,
        [COLUNA],
        unique=False,
    )


def downgrade():
    op.drop_index(
        op.f(
            "ix_audiencia_engenharia_bits_"
            "consentimento_origem"
        ),
        table_name=TABELA,
    )

    op.drop_column(
        TABELA,
        COLUNA,
    )
