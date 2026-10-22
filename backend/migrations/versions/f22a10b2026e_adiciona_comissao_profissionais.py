"""Adiciona campos de comissao aos profissionais.

Revision ID: f22a10b2026e
Revises: f22a10b2026d

Compativel com instalacoes que executaram
o script legado de comissoes.
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026e"
down_revision = "f22a10b2026d"
branch_labels = None
depends_on = None

TABELA = "profissionais"

CAMPOS = {
    "comissao_tipo": (
        sa.String(),
        sa.text("'nenhuma'"),
    ),
    "comissao_valor": (
        sa.Float(),
        sa.text("0"),
    ),
}


def _validar_coluna(coluna, nome):
    if coluna["nullable"]:
        raise RuntimeError(
            "Campo de comissao permite NULL: " + nome
        )

    tipo = coluna["type"]

    if nome == "comissao_tipo":
        if not isinstance(tipo, sa.String):
            raise RuntimeError(
                "Tipo incompat?vel: comissao_tipo"
            )
    else:
        if not isinstance(tipo, sa.Float):
            raise RuntimeError(
                "Tipo incompat?vel: comissao_valor"
            )

    padrao = str(
        coluna.get("default") or ""
    ).lower().strip()

    if nome == "comissao_tipo":
        if "nenhuma" not in padrao:
            raise RuntimeError(
                "Default incompat?vel: comissao_tipo"
            )
    else:
        # PostgreSQL pode apresentar o default como 0,
        # 0.0 ou uma expressao com cast.
        if not padrao:
            raise RuntimeError(
                "Default ausente: comissao_valor"
            )


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    if not inspector.has_table(TABELA):
        raise RuntimeError(
            "Tabela profissionais ausente."
        )

    existentes = {
        coluna["name"]: coluna
        for coluna in inspector.get_columns(TABELA)
    }

    for nome, (tipo, padrao) in CAMPOS.items():
        if nome not in existentes:
            op.add_column(
                TABELA,
                sa.Column(
                    nome,
                    tipo,
                    nullable=False,
                    server_default=padrao,
                ),
            )

    # Reconsultar a estrutura real apos o ALTER TABLE.
    inspector = sa.inspect(bind)

    colunas = {
        coluna["name"]: coluna
        for coluna in inspector.get_columns(TABELA)
    }

    for nome in CAMPOS:
        if nome not in colunas:
            raise RuntimeError(
                "Campo ausente apos upgrade: " + nome
            )

        _validar_coluna(colunas[nome], nome)


def downgrade():
    # Os campos podem existir antes desta migration.
    # Nao remover dados financeiros automaticamente.
    raise RuntimeError(
        "Downgrade automatico bloqueado: "
        "campos de comissao podem conter dados "
        "preexistentes. Exige reversao supervisionada."
    )
