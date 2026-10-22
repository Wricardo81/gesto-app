"""Cria tabela de vinculos entre servicos e profissionais.

Revision ID: f22a10b2026d
Revises: f22a10b2026c

Compatibilidade:
- instala a tabela ausente;
- preserva tabela criada pelo script legado;
- valida estrutura antes de aceitar uma tabela existente.
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026d"
down_revision = "f22a10b2026c"
branch_labels = None
depends_on = None

TABELA = "servico_profissionais"

INDICES = {
    "ix_servico_profissionais_id": ["id"],
    "ix_servico_profissionais_barbearia_slug": ["barbearia_slug"],
    "ix_servico_profissionais_servico_id": ["servico_id"],
    "ix_servico_profissionais_profissional_id": ["profissional_id"],
}


def _validar_tabela(bind):
    inspector = sa.inspect(bind)

    colunas = {
        coluna["name"]: coluna
        for coluna in inspector.get_columns(TABELA)
    }

    obrigatorias = {
        "id",
        "barbearia_slug",
        "servico_id",
        "profissional_id",
        "criado_em",
    }

    faltantes = obrigatorias - set(colunas)

    if faltantes:
        raise RuntimeError(
            "Tabela servico_profissionais incompleta: "
            + ", ".join(sorted(faltantes))
        )

    for nome in obrigatorias:
        if colunas[nome]["nullable"]:
            raise RuntimeError(
                "Coluna deveria ser NOT NULL: " + nome
            )

    for nome in ("id", "servico_id", "profissional_id"):
        if not isinstance(colunas[nome]["type"], sa.Integer):
            raise RuntimeError(
                "Tipo inteiro esperado: " + nome
            )

    if not isinstance(
        colunas["barbearia_slug"]["type"], sa.String
    ):
        raise RuntimeError("Tipo invalido: barbearia_slug")

    if not isinstance(colunas["criado_em"]["type"], sa.DateTime):
        raise RuntimeError("Tipo invalido: criado_em")

    pk = inspector.get_pk_constraint(TABELA)

    if pk.get("constrained_columns") != ["id"]:
        raise RuntimeError("Chave primaria incompat?vel.")

    unicas = inspector.get_unique_constraints(TABELA)

    esperado = {
        "barbearia_slug",
        "servico_id",
        "profissional_id",
    }

    if not any(
        item.get("name") == "uq_servico_profissional_tenant"
        and set(item.get("column_names") or []) == esperado
        for item in unicas
    ):
        raise RuntimeError(
            "Restricao unica por tenant/servico/profissional ausente."
        )

    estrangeiras = inspector.get_foreign_keys(TABELA)

    for coluna, destino in (
        ("servico_id", "servicos"),
        ("profissional_id", "profissionais"),
    ):
        if not any(
            item.get("referred_table") == destino
            and item.get("constrained_columns") == [coluna]
            and item.get("referred_columns") == ["id"]
            for item in estrangeiras
        ):
            raise RuntimeError(
                "Chave estrangeira ausente: " + coluna
            )


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if TABELA not in inspector.get_table_names():
        op.create_table(
            TABELA,
            sa.Column(
                "id",
                sa.Integer(),
                primary_key=True,
                nullable=False,
            ),
            sa.Column(
                "barbearia_slug",
                sa.String(),
                nullable=False,
            ),
            sa.Column(
                "servico_id",
                sa.Integer(),
                nullable=False,
            ),
            sa.Column(
                "profissional_id",
                sa.Integer(),
                nullable=False,
            ),
            sa.Column(
                "criado_em",
                sa.DateTime(),
                nullable=False,
                server_default=sa.func.now(),
            ),
            sa.ForeignKeyConstraint(
                ["servico_id"],
                ["servicos.id"],
            ),
            sa.ForeignKeyConstraint(
                ["profissional_id"],
                ["profissionais.id"],
            ),
            sa.UniqueConstraint(
                "barbearia_slug",
                "servico_id",
                "profissional_id",
                name="uq_servico_profissional_tenant",
            ),
        )

    _validar_tabela(bind)

    inspector = sa.inspect(bind)

    existentes = {
        indice["name"]
        for indice in inspector.get_indexes(TABELA)
    }

    for nome, colunas in INDICES.items():
        if nome not in existentes:
            op.create_index(
                nome,
                TABELA,
                colunas,
                unique=False,
            )

    _validar_tabela(bind)


def downgrade():
    # A tabela pode ter sido criada anteriormente pelo script legado.
    # Remover automaticamente poderia destruir dados de producao.
    raise RuntimeError(
        "Downgrade automatico bloqueado: "
        "servico_profissionais pode conter dados preexistentes. "
        "Exige procedimento de migracao reversa supervisionado."
    )
