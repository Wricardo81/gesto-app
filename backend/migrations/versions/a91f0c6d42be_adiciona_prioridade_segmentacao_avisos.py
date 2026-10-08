"""adiciona prioridade e segmentacao aos avisos

Revision ID: a91f0c6d42be
Revises: f6b2d8c41a75
Create Date: 2026-10-08

Mantem retrocompatibilidade:
- prioridade = normal
- segmentacao_audiencia = sem_segmentacao

Avisos antigos continuam com o mesmo alcance atual.
"""

from alembic import op
import sqlalchemy as sa


revision = "a91f0c6d42be"
down_revision = "f6b2d8c41a75"
branch_labels = None
depends_on = None


TABELA = "avisos_plataforma"


def upgrade() -> None:
    op.add_column(
        TABELA,
        sa.Column(
            "prioridade",
            sa.String(length=20),
            nullable=False,
            server_default="normal",
        ),
    )

    op.add_column(
        TABELA,
        sa.Column(
            "segmentacao_audiencia",
            sa.String(length=30),
            nullable=False,
            server_default="sem_segmentacao",
        ),
    )

    op.create_index(
        "ix_avisos_plataforma_prioridade",
        TABELA,
        ["prioridade"],
        unique=False,
    )

    op.create_index(
        "ix_avisos_plataforma_segmentacao_audiencia",
        TABELA,
        ["segmentacao_audiencia"],
        unique=False,
    )

    op.create_check_constraint(
        "ck_avisos_plataforma_prioridade",
        TABELA,
        "prioridade IN ('normal', 'alta', 'critica')",
    )

    op.create_check_constraint(
        "ck_avisos_plataforma_segmentacao_audiencia",
        TABELA,
        "segmentacao_audiencia IN "
        "('sem_segmentacao', 'produto')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_avisos_plataforma_segmentacao_audiencia",
        TABELA,
        type_="check",
    )

    op.drop_constraint(
        "ck_avisos_plataforma_prioridade",
        TABELA,
        type_="check",
    )

    op.drop_index(
        "ix_avisos_plataforma_segmentacao_audiencia",
        table_name=TABELA,
    )

    op.drop_index(
        "ix_avisos_plataforma_prioridade",
        table_name=TABELA,
    )

    op.drop_column(
        TABELA,
        "segmentacao_audiencia",
    )

    op.drop_column(
        TABELA,
        "prioridade",
    )
