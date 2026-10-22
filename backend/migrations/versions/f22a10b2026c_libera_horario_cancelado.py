"""Permite reutilizar horarios de agendamentos cancelados.

Revision ID: f22a10b2026c
Revises: c8b1e2f4a901
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026c"
down_revision = "c8b1e2f4a901"
branch_labels = None
depends_on = None


TABELA = "agendamentos"
RESTRICAO_ANTIGA = "uq_agendamentos_slot_exato"
INDICE_NOVO = "uq_agendamentos_slot_ativo"

COLUNAS = [
    "barbearia_slug",
    "profissional",
    "data",
    "horario",
]


def _verificar_dialeto():
    dialeto = op.get_bind().dialect.name

    if dialeto not in {"postgresql", "sqlite"}:
        raise RuntimeError(
            "Migration suporta apenas PostgreSQL e SQLite."
        )

    return dialeto


def upgrade():
    dialeto = _verificar_dialeto()

    conexao = op.get_bind()

    if dialeto == "postgresql":
        # Evitar espera indefinida por bloqueios e
        # limitar a duracao das instrucoes.
        # SET LOCAL vale apenas para a transacao atual.
        conexao.execute(
            sa.text("SET LOCAL lock_timeout = '5s'")
        )
        conexao.execute(
            sa.text("SET LOCAL statement_timeout = '60s'")
        )

        # Diagnostico preventivo: nao criar um indice
        # unico parcial sobre registros ativos duplicados.
        # No modo --sql, Alembic emite instrucoes,
        # mas nao fornece resultados de consultas.
        # A checagem abaixo depende de conexao real.
        if not op.get_context().as_sql:
            duplicado_ativo = conexao.execute(
                sa.text("""
                SELECT 1
                FROM agendamentos
                WHERE status <> 'cancelado'
                GROUP BY
                    barbearia_slug,
                    profissional,
                    data,
                    horario
                HAVING COUNT(*) > 1
                LIMIT 1
                """)
            ).first()

            if duplicado_ativo is not None:
                raise RuntimeError(
                    "Migration bloqueada: existem reservas "
                    "ativas duplicadas para o mesmo horario."
                )

    # Remover a restricao global antiga.
    with op.batch_alter_table(TABELA) as batch:
        batch.drop_constraint(
            RESTRICAO_ANTIGA,
            type_="unique",
        )

    # Apenas reservas nao canceladas ocupam o slot.
    condicao = sa.text("status <> 'cancelado'")

    argumentos = {}

    if dialeto == "postgresql":
        argumentos["postgresql_where"] = condicao
    else:
        argumentos["sqlite_where"] = condicao

    op.create_index(
        INDICE_NOVO,
        TABELA,
        COLUNAS,
        unique=True,
        **argumentos,
    )


def downgrade():
    _verificar_dialeto()

    # ATENCAO: se houver reservas canceladas e ativas
    # com o mesmo slot, a restricao global antiga
    # nao podera ser restaurada sem reconciliar dados.
    # O indice parcial e mantido caso a restauracao
    # nao seja possivel.

    conexao = op.get_bind()

    duplicados = conexao.execute(
        sa.text("""
            SELECT
                barbearia_slug,
                profissional,
                data,
                horario,
                COUNT(*) AS quantidade
            FROM agendamentos
            GROUP BY
                barbearia_slug,
                profissional,
                data,
                horario
            HAVING COUNT(*) > 1
            LIMIT 1
        """)
    ).first()

    if duplicados is not None:
        raise RuntimeError(
            "Downgrade bloqueado: existem horarios "
            "reutilizados apos cancelamento. "
            "Reconcilie os dados antes de restaurar "
            "a restricao global."
        )

    op.drop_index(
        INDICE_NOVO,
        table_name=TABELA,
    )

    with op.batch_alter_table(TABELA) as batch:
        batch.create_unique_constraint(
            RESTRICAO_ANTIGA,
            COLUNAS,
        )
