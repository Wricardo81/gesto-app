"""Testes reais da integridade multi-tenant no PostgreSQL.

Executar somente com BITSAGENDA_TEST_DATABASE_URL apontando
para bitsagenda_homolog_22f22, PostgreSQL local.

Todas as escritas ficam dentro de transacoes revertidas.
"""

import os
import uuid

import pytest
import sqlalchemy as sa
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool


BANCO = "bitsagenda_homolog_22f22"
REVISAO = "f22a10b2026h"

UQ = "uq_profissionais_tenant_id"
FK = "fk_agendamentos_tenant_profissional"
CK = "ck_agendamentos_profissional_id_tenant_valido"


@pytest.fixture
def conn():
    endereco = os.environ.get(
        "BITSAGENDA_TEST_DATABASE_URL"
    )

    if not endereco:
        pytest.skip(
            "Defina BITSAGENDA_TEST_DATABASE_URL "
            "para executar a integracao PostgreSQL."
        )

    url = make_url(endereco)

    assert url.drivername == "postgresql+psycopg"
    assert url.host == "127.0.0.1"
    assert url.port == 5432
    assert url.database == BANCO
    assert url.username == "postgres"

    engine = sa.create_engine(
        url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 5},
    )

    try:
        with engine.connect() as conexao:
            transacao = conexao.begin()

            try:
                conexao.execute(sa.text(
                    "SET LOCAL statement_timeout = '15000ms'"
                ))
                conexao.execute(sa.text(
                    "SET LOCAL lock_timeout = '5000ms'"
                ))

                identidade = conexao.execute(sa.text("""
                    SELECT current_database(),
                           current_user,
                           host(inet_server_addr()),
                           inet_server_port(),
                           pg_is_in_recovery(),
                           current_setting(
                               'server_version_num'
                           )::integer
                """)).one()

                assert identidade[0] == BANCO
                assert identidade[1] == "postgres"
                assert identidade[2] == "127.0.0.1"
                assert identidade[3] == 5432
                assert identidade[4] is False
                assert identidade[5] // 10000 == 18

                revisoes = conexao.execute(sa.text("""
                    SELECT version_num
                    FROM public.alembic_version
                """)).scalars().all()

                assert revisoes == [REVISAO]

                yield conexao

            finally:
                transacao.rollback()

    finally:
        engine.dispose()


def _restricoes(conn):
    return {
        nome: (tipo, definicao)
        for nome, tipo, definicao in conn.execute(sa.text("""
            SELECT conname, contype,
                   pg_get_constraintdef(oid)
            FROM pg_constraint
            WHERE conrelid IN (
                'public.agendamentos'::regclass,
                'public.profissionais'::regclass
            )
        """)).all()
    }


def _profissional(conn, tenant, nome):
    return conn.execute(sa.text("""
        INSERT INTO public.profissionais (
            barbearia_slug,
            nome,
            comissao_tipo,
            comissao_valor
        )
        VALUES (:tenant, :nome, 'nenhuma', 0)
        RETURNING id
    """), {
        "tenant": tenant,
        "nome": nome,
    }).scalar_one()


def _reserva(conn, tenant, profissional_id, nome):
    return conn.execute(sa.text("""
        INSERT INTO public.agendamentos (
            barbearia_slug,
            cliente_nome,
            servico,
            profissional,
            profissional_id,
            data,
            horario,
            status
        )
        VALUES (
            :tenant,
            'Cliente Homologacao',
            'Servico Homologacao',
            :nome,
            :profissional_id,
            CURRENT_DATE + 10,
            '10:00',
            'confirmado'
        )
        RETURNING id
    """), {
        "tenant": tenant,
        "nome": nome,
        "profissional_id": profissional_id,
    }).scalar_one()


def _esperar_erro(conn, sqlstate, operacao):
    savepoint = conn.begin_nested()

    try:
        with pytest.raises(sa.exc.IntegrityError) as capturado:
            operacao()

        codigo = getattr(
            capturado.value.orig,
            "sqlstate",
            None,
        )

        assert codigo == sqlstate

    finally:
        savepoint.rollback()


def _tenants():
    marcador = uuid.uuid4().hex[:16]
    return (
        "pg-integridade-a-" + marcador,
        "pg-integridade-b-" + marcador,
    )


def test_restricoes_da_migration_37(conn):
    restricoes = _restricoes(conn)

    assert restricoes[UQ][0] == "u"
    assert restricoes[FK][0] == "f"
    assert restricoes[CK][0] == "c"

    assert (
        "FOREIGN KEY (barbearia_slug, profissional_id)"
        in restricoes[FK][1]
    )

    assert (
        "ON DELETE SET NULL (profissional_id)"
        in restricoes[FK][1]
    )

    assert (
        "fk_agendamentos_profissional_id_profissionais"
        in restricoes
    )


def test_bloqueia_profissional_de_outro_tenant(conn):
    tenant_a, tenant_b = _tenants()

    id_a = _profissional(
        conn, tenant_a, "Profissional A"
    )

    _profissional(
        conn, tenant_b, "Profissional B"
    )

    _reserva(
        conn, tenant_a, id_a, "Profissional A"
    )

    _esperar_erro(
        conn,
        "23503",
        lambda: _reserva(
            conn, tenant_b, id_a, "Profissional A"
        ),
    )


@pytest.mark.parametrize(
    "tenant_invalido",
    [None, "", "   "],
)
def test_bloqueia_id_com_tenant_invalido(
    conn, tenant_invalido
):
    tenant_a, _ = _tenants()

    id_a = _profissional(
        conn, tenant_a, "Profissional A"
    )

    _esperar_erro(
        conn,
        "23514",
        lambda: _reserva(
            conn,
            tenant_invalido,
            id_a,
            "Profissional A",
        ),
    )


def test_exclusao_preserva_tenant_e_nome(conn):
    tenant_a, _ = _tenants()

    id_a = _profissional(
        conn, tenant_a, "Profissional A"
    )

    reserva_id = _reserva(
        conn, tenant_a, id_a, "Profissional A"
    )

    conn.execute(sa.text("""
        DELETE FROM public.profissionais
        WHERE id = :id
          AND barbearia_slug = :tenant
    """), {
        "id": id_a,
        "tenant": tenant_a,
    })

    historico = conn.execute(sa.text("""
        SELECT barbearia_slug,
               profissional,
               profissional_id
        FROM public.agendamentos
        WHERE id = :id
    """), {
        "id": reserva_id,
    }).one()

    assert historico[0] == tenant_a
    assert historico[1] == "Profissional A"
    assert historico[2] is None
