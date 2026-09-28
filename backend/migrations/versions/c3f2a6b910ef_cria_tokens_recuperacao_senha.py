"""cria tokens recuperacao senha

Revision ID: c3f2a6b910ef
Revises: 7d17b001a001
Create Date: 2026-09-28
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3f2a6b910ef"
down_revision: Union[str, Sequence[str], None] = (
    "7d17b001a001"
)
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABELA = "tokens_recuperacao_senha"


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(
        bind
    )

    if TABELA in inspector.get_table_names():
        return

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
            "barbearia_slug",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "email",
            sa.String(),
            nullable=False,
        ),

        sa.Column(
            "token_hash",
            sa.String(length=64),
            nullable=False,
        ),

        sa.Column(
            "criado_em",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),

        sa.Column(
            "expira_em",
            sa.DateTime(),
            nullable=False,
        ),

        sa.Column(
            "usado_em",
            sa.DateTime(),
            nullable=True,
        ),

        sa.ForeignKeyConstraint(
            ["barbearia_id"],
            ["barbearias.id"],
        ),

        sa.PrimaryKeyConstraint(
            "id"
        ),

        sa.UniqueConstraint(
            "token_hash",
            name="uq_tokens_recuperacao_senha_hash",
        ),
    )

    op.create_index(
        "ix_tokens_recuperacao_senha_barbearia_id",
        TABELA,
        ["barbearia_id"],
        unique=False,
    )

    op.create_index(
        "ix_tokens_recuperacao_senha_barbearia_slug",
        TABELA,
        ["barbearia_slug"],
        unique=False,
    )

    op.create_index(
        "ix_tokens_recuperacao_senha_email",
        TABELA,
        ["email"],
        unique=False,
    )

    op.create_index(
        "ix_tokens_recuperacao_senha_token_hash",
        TABELA,
        ["token_hash"],
        unique=True,
    )

    op.create_index(
        "ix_tokens_recuperacao_senha_expira_em",
        TABELA,
        ["expira_em"],
        unique=False,
    )

    op.create_index(
        "ix_tokens_recuperacao_senha_usado_em",
        TABELA,
        ["usado_em"],
        unique=False,
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(
        bind
    )

    if TABELA not in inspector.get_table_names():
        return

    op.drop_table(
        TABELA
    )
