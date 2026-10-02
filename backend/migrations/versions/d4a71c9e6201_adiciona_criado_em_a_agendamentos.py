"""adiciona criado_em a agendamentos

Revision ID: d4a71c9e6201
Revises: c3f2a6b910ef
Create Date: 2026-10-02
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d4a71c9e6201"
down_revision: Union[str, Sequence[str], None] = "c3f2a6b910ef"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABELA = "agendamentos"
COLUNA = "criado_em"
INDICE = "ix_agendamentos_criado_em"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if TABELA not in inspector.get_table_names():
        return

    colunas = {
        coluna["name"]
        for coluna in inspector.get_columns(TABELA)
    }

    if COLUNA not in colunas:
        # Registros legados permanecem NULL:
        # nao existe timestamp historico confiavel.
        op.add_column(
            TABELA,
            sa.Column(
                COLUNA,
                sa.DateTime(),
                nullable=True,
            ),
        )

    op.alter_column(
        TABELA,
        COLUNA,
        existing_type=sa.DateTime(),
        nullable=True,
        server_default=sa.func.now(),
    )

    inspector = sa.inspect(bind)

    indices = {
        indice["name"]
        for indice in inspector.get_indexes(TABELA)
    }

    if INDICE not in indices:
        op.create_index(
            INDICE,
            TABELA,
            [COLUNA],
            unique=False,
        )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if TABELA not in inspector.get_table_names():
        return

    indices = {
        indice["name"]
        for indice in inspector.get_indexes(TABELA)
    }

    if INDICE in indices:
        op.drop_index(
            INDICE,
            table_name=TABELA,
        )

    inspector = sa.inspect(bind)

    colunas = {
        coluna["name"]
        for coluna in inspector.get_columns(TABELA)
    }

    if COLUNA in colunas:
        op.drop_column(
            TABELA,
            COLUNA,
        )
