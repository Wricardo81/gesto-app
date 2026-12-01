"""
Cria estrutura das contas do cliente final.

Revision ID: c504cliente26a
Revises: b236otp2026a

ATENCAO:
Nao aplicar em ambiente compartilhado sem verificar
o estado atual do esquema e a revisao Alembic aplicada.
"""

revision = "c504cliente26a"
down_revision = "b236otp2026a"
branch_labels = None
depends_on = None


"""
Rascunho isolado das cinco tabelas do cliente final.

NAO e uma revisao Alembic registrada.
Nao importar nem executar diretamente em producao.

A revisao pai sera decidida apos verificar a cadeia
Alembic e o estado do banco de destino.
"""

import sqlalchemy as sa
from alembic import op


TABELAS = (
    "contas_clientes_finais",
    "tokens_confirmacao_email_cliente",
    "limites_login_cliente_final",
    "tokens_recuperacao_senha_cliente_final",
    "vinculos_contas_agendamentos",
)


def upgrade():
    op.create_table(
        "contas_clientes_finais",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(160), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("telefone", sa.String(30), nullable=True),
        sa.Column("senha_hash", sa.String(255), nullable=False),
        sa.Column("email_confirmado_em", sa.DateTime(), nullable=True),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(), nullable=False),
        sa.Column("sessao_versao", sa.Integer(), nullable=False),
    )
    op.create_index(
        "ix_contas_clientes_finais_email",
        "contas_clientes_finais",
        ["email"],
        unique=True,
    )
    op.create_index(
        "ix_contas_clientes_finais_id",
        "contas_clientes_finais",
        ["id"],
        unique=False,
    )

    op.create_table(
        "tokens_confirmacao_email_cliente",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conta_cliente_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("expira_em", sa.DateTime(), nullable=False),
        sa.Column("utilizado_em", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["conta_cliente_id"],
            ["contas_clientes_finais.id"],
        ),
    )
    op.create_index(
        "ix_tokens_confirmacao_email_cliente_conta_cliente_id",
        "tokens_confirmacao_email_cliente",
        ["conta_cliente_id"],
        unique=False,
    )
    op.create_index(
        "ix_tokens_confirmacao_email_cliente_id",
        "tokens_confirmacao_email_cliente",
        ["id"],
        unique=False,
    )
    op.create_index(
        "ix_tokens_confirmacao_email_cliente_token_hash",
        "tokens_confirmacao_email_cliente",
        ["token_hash"],
        unique=True,
    )

    op.create_table(
        "limites_login_cliente_final",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("chave_hash", sa.String(64), nullable=False),
        sa.Column("janela_inicio", sa.DateTime(), nullable=False),
        sa.Column("tentativas", sa.Integer(), nullable=False),
        sa.Column("bloqueado_ate", sa.DateTime(), nullable=True),
    )
    op.create_index(
        "ix_limites_login_cliente_final_chave_hash",
        "limites_login_cliente_final",
        ["chave_hash"],
        unique=True,
    )

    op.create_table(
        "tokens_recuperacao_senha_cliente_final",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conta_cliente_id", sa.Integer(), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("criado_em", sa.DateTime(), nullable=False),
        sa.Column("expira_em", sa.DateTime(), nullable=False),
        sa.Column("utilizado_em", sa.DateTime(), nullable=True),
        sa.Column("revogado_em", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["conta_cliente_id"],
            ["contas_clientes_finais.id"],
        ),
    )
    op.create_index(
        "ix_tokens_recuperacao_senha_cliente_final_conta_cliente_id",
        "tokens_recuperacao_senha_cliente_final",
        ["conta_cliente_id"],
        unique=False,
    )
    op.create_index(
        "ix_tokens_recuperacao_senha_cliente_final_token_hash",
        "tokens_recuperacao_senha_cliente_final",
        ["token_hash"],
        unique=True,
    )

    op.create_table(
        "vinculos_contas_agendamentos",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("conta_cliente_id", sa.Integer(), nullable=False),
        sa.Column("agendamento_id", sa.Integer(), nullable=False),
        sa.Column("origem_comprovacao", sa.String(40), nullable=False),
        sa.Column("vinculado_em", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conta_cliente_id"],
            ["contas_clientes_finais.id"],
        ),
        sa.ForeignKeyConstraint(
            ["agendamento_id"],
            ["agendamentos.id"],
        ),
    )
    op.create_index(
        "ix_vinculos_contas_agendamentos_agendamento_id",
        "vinculos_contas_agendamentos",
        ["agendamento_id"],
        unique=True,
    )
    op.create_index(
        "ix_vinculos_contas_agendamentos_conta_cliente_id",
        "vinculos_contas_agendamentos",
        ["conta_cliente_id"],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_vinculos_contas_agendamentos_conta_cliente_id",
        table_name="vinculos_contas_agendamentos",
    )
    op.drop_index(
        "ix_vinculos_contas_agendamentos_agendamento_id",
        table_name="vinculos_contas_agendamentos",
    )
    op.drop_table("vinculos_contas_agendamentos")

    op.drop_index(
        "ix_tokens_recuperacao_senha_cliente_final_token_hash",
        table_name="tokens_recuperacao_senha_cliente_final",
    )
    op.drop_index(
        "ix_tokens_recuperacao_senha_cliente_final_conta_cliente_id",
        table_name="tokens_recuperacao_senha_cliente_final",
    )
    op.drop_table("tokens_recuperacao_senha_cliente_final")

    op.drop_index(
        "ix_limites_login_cliente_final_chave_hash",
        table_name="limites_login_cliente_final",
    )
    op.drop_table("limites_login_cliente_final")

    op.drop_index(
        "ix_tokens_confirmacao_email_cliente_token_hash",
        table_name="tokens_confirmacao_email_cliente",
    )
    op.drop_index(
        "ix_tokens_confirmacao_email_cliente_id",
        table_name="tokens_confirmacao_email_cliente",
    )
    op.drop_index(
        "ix_tokens_confirmacao_email_cliente_conta_cliente_id",
        table_name="tokens_confirmacao_email_cliente",
    )
    op.drop_table("tokens_confirmacao_email_cliente")

    op.drop_index(
        "ix_contas_clientes_finais_id",
        table_name="contas_clientes_finais",
    )
    op.drop_index(
        "ix_contas_clientes_finais_email",
        table_name="contas_clientes_finais",
    )
    op.drop_table("contas_clientes_finais")
