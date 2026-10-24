"""Protege referencia ao profissional entre tenants.

Revision ID: f22a10b2026h
Revises: f22a10b2026g

A migration nao altera agendamentos historicos.
Mantem a FK simples durante a transicao.
"""

from alembic import op
import sqlalchemy as sa


revision = "f22a10b2026h"
down_revision = "f22a10b2026g"
branch_labels = None
depends_on = None

UQ = "uq_profissionais_tenant_id"
FK = "fk_agendamentos_tenant_profissional"
CK = "ck_agendamentos_profissional_id_tenant_valido"


def _validar_postgresql(bind):
    if bind.dialect.name != "postgresql":
        raise RuntimeError(
            "Migration 37 exige PostgreSQL."
        )

    versao = int(
        bind.execute(sa.text("""
            SELECT current_setting('server_version_num')
        """)).scalar_one()
    )

    if versao < 150000:
        raise RuntimeError(
            "PostgreSQL 15 ou superior necessario."
        )


def _validar_dados(bind):
    invalidos = bind.execute(sa.text("""
        SELECT COUNT(*)
        FROM public.agendamentos AS a
        LEFT JOIN public.profissionais AS p
          ON p.id = a.profissional_id
        WHERE a.profissional_id IS NOT NULL
          AND (
              a.barbearia_slug IS NULL
              OR btrim(a.barbearia_slug) = ''
              OR p.id IS NULL
              OR p.barbearia_slug IS DISTINCT FROM
                 a.barbearia_slug
          )
    """)).scalar_one()

    if invalidos:
        raise RuntimeError(
            "Existem agendamentos com referencia "
            "invalida ao profissional."
        )

    invalidos_profissionais = bind.execute(sa.text("""
        SELECT COUNT(*)
        FROM public.profissionais
        WHERE barbearia_slug IS NULL
           OR btrim(barbearia_slug) = ''
    """)).scalar_one()

    if invalidos_profissionais:
        raise RuntimeError(
            "Existem profissionais sem tenant valido."
        )


def upgrade():
    bind = op.get_bind()
    _validar_postgresql(bind)

    inspector = sa.inspect(bind)

    for tabela in ("agendamentos", "profissionais"):
        if not inspector.has_table(tabela, schema="public"):
            raise RuntimeError(
                "Tabela ausente: " + tabela
            )

    colunas_agendamentos = {
        coluna["name"]
        for coluna in inspector.get_columns(
            "agendamentos", schema="public"
        )
    }

    colunas_profissionais = {
        coluna["name"]
        for coluna in inspector.get_columns(
            "profissionais", schema="public"
        )
    }

    if not {
        "barbearia_slug", "profissional_id"
    } <= colunas_agendamentos:
        raise RuntimeError(
            "Colunas de agendamentos ausentes."
        )

    if not {
        "barbearia_slug", "id"
    } <= colunas_profissionais:
        raise RuntimeError(
            "Colunas de profissionais ausentes."
        )

    nomes = {
        registro[0]
        for registro in bind.execute(sa.text("""
            SELECT conname
            FROM pg_constraint
            WHERE conrelid IN (
                'public.agendamentos'::regclass,
                'public.profissionais'::regclass
            )
        """)).all()
    }

    if any(nome in nomes for nome in (UQ, FK, CK)):
        raise RuntimeError(
            "Restricao da migration 37 ja existe."
        )

    # Evita concorrencia entre a validacao e a criacao.
    bind.execute(sa.text("""
        LOCK TABLE public.agendamentos,
                   public.profissionais
        IN SHARE ROW EXCLUSIVE MODE
    """))

    _validar_dados(bind)

    op.create_unique_constraint(
        UQ,
        "profissionais",
        ["barbearia_slug", "id"],
        schema="public",
    )

    op.execute(sa.text("""
        ALTER TABLE public.agendamentos
        ADD CONSTRAINT ck_agendamentos_profissional_id_tenant_valido
        CHECK (
            profissional_id IS NULL
            OR (
                barbearia_slug IS NOT NULL
                AND btrim(barbearia_slug) <> ''
            )
        )
    """))

    # PostgreSQL 15+ permite limpar apenas profissional_id,
    # mantendo barbearia_slug no registro historico.
    op.execute(sa.text("""
        ALTER TABLE public.agendamentos
        ADD CONSTRAINT fk_agendamentos_tenant_profissional
        FOREIGN KEY (barbearia_slug, profissional_id)
        REFERENCES public.profissionais
            (barbearia_slug, id)
        ON DELETE SET NULL (profissional_id)
    """))


def downgrade():
    bind = op.get_bind()
    _validar_postgresql(bind)

    inspector = sa.inspect(bind)

    fks = {
        fk["name"]
        for fk in inspector.get_foreign_keys(
            "agendamentos", schema="public"
        )
    }

    restricoes = {
        registro[0]
        for registro in bind.execute(sa.text("""
            SELECT conname
            FROM pg_constraint
            WHERE conrelid IN (
                'public.agendamentos'::regclass,
                'public.profissionais'::regclass
            )
        """)).all()
    }

    if FK not in fks or UQ not in restricoes or CK not in restricoes:
        raise RuntimeError(
            "Estrutura inesperada no downgrade."
        )

    # Mantem dados e coluna; remove apenas as
    # restricoes introduzidas nesta revisao.
    op.drop_constraint(
        FK,
        "agendamentos",
        type_="foreignkey",
        schema="public",
    )

    op.drop_constraint(
        CK,
        "agendamentos",
        type_="check",
        schema="public",
    )

    op.drop_constraint(
        UQ,
        "profissionais",
        type_="unique",
        schema="public",
    )
