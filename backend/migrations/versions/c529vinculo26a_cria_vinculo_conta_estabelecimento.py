"""
Cria vinculo entre conta do cliente e estabelecimento.

Revision ID: c529vinculo26a
Revises: c504cliente26a

Esta revisao cria somente o esquema de relacionamento.
Nao concede acesso nem ativa vinculos automaticamente.

Antes de aplicar em ambiente compartilhado:
verificar a revisao Alembic efetivamente aplicada,
o esquema existente e a estrategia de deploy.
"""

revision = "c529vinculo26a"
down_revision = "c504cliente26a"
branch_labels = None
depends_on = None


"""Rascunho da migration de vinculo entre conta e estabelecimento.

Ainda nao e uma revision Alembic oficial.
Nao executar em ambiente compartilhado.
"""

from alembic import op
import sqlalchemy as sa


def upgrade():
    op.create_table(
        "vinculos_contas_estabelecimentos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "conta_cliente_id",
            sa.Integer(),
            sa.ForeignKey("contas_clientes_finais.id"),
            nullable=False,
        ),
        sa.Column(
            "barbearia_id",
            sa.Integer(),
            sa.ForeignKey("barbearias.id"),
            nullable=False,
        ),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column(
            "origem_comprovacao",
            sa.String(),
            nullable=True,
        ),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("ativado_em", sa.DateTime(), nullable=True),
        sa.UniqueConstraint(
            "conta_cliente_id",
            "barbearia_id",
            name="uq_vinculo_conta_estabelecimento",
        ),
    )

    op.create_index(
        "ix_vinculos_contas_estabelecimentos_conta_cliente_id",
        "vinculos_contas_estabelecimentos",
        ["conta_cliente_id"],
    )

    op.create_index(
        "ix_vinculos_contas_estabelecimentos_barbearia_id",
        "vinculos_contas_estabelecimentos",
        ["barbearia_id"],
    )


def downgrade():
    op.drop_index(
        "ix_vinculos_contas_estabelecimentos_barbearia_id",
        table_name="vinculos_contas_estabelecimentos",
    )

    op.drop_index(
        "ix_vinculos_contas_estabelecimentos_conta_cliente_id",
        table_name="vinculos_contas_estabelecimentos",
    )

    op.drop_table("vinculos_contas_estabelecimentos")
