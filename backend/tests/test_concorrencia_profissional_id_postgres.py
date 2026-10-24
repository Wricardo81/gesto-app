"""Concorrencia real entre reserva e exclusao no PostgreSQL local.

Executar somente com BITSAGENDA_TEST_DATABASE_URL apontando
para bitsagenda_homolog_22f22, revision 37.
"""

import os
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Event
from unittest.mock import patch

import pytest
import sqlalchemy as sa
from fastapi import HTTPException
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

import models
from services import agendamento_service, profissional_service


BANCO = "bitsagenda_homolog_22f22"
REVISAO = "f22a10b2026h"
HORARIO = "10:00"


@pytest.fixture
def engine_pg():
    endereco = os.environ.get("BITSAGENDA_TEST_DATABASE_URL")

    if not endereco:
        pytest.skip("URL de homologacao nao configurada.")

    url = make_url(endereco)

    assert url.drivername == "postgresql+psycopg"
    assert url.username == "postgres"
    assert url.host == "127.0.0.1"
    assert url.port == 5432
    assert url.database == BANCO

    engine = sa.create_engine(
        url,
        poolclass=NullPool,
        connect_args={"connect_timeout": 5},
    )

    try:
        with engine.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            identidade = conn.execute(sa.text("""
                SELECT current_database(),
                       current_user,
                       host(inet_server_addr()),
                       inet_server_port(),
                       pg_is_in_recovery(),
                       current_setting('server_version_num')::integer
            """)).one()

            assert tuple(identidade[:5]) == (
                BANCO, "postgres", "127.0.0.1", 5432, False
            )
            assert identidade[5] // 10000 == 18

            revisoes = conn.execute(sa.text("""
                SELECT version_num FROM public.alembic_version
            """)).scalars().all()

            assert revisoes == [REVISAO]

        yield engine

    finally:
        engine.dispose()


def _limpar(engine, tenant):
    """Limpeza apenas dos registros do tenant temporario."""
    with engine.begin() as conn:
        conn.execute(sa.text(
            "SET LOCAL statement_timeout = '15000ms'"
        ))

        conn.execute(sa.text(
            "SET LOCAL lock_timeout = '5000ms'"
        ))

        for tabela in (
            "outbox_push",
            "agendamentos",
            "servico_profissionais",
            "profissionais",
            "servicos",
        ):
            assert tabela in (
                "outbox_push",
                "agendamentos",
                "servico_profissionais",
                "profissionais",
                "servicos",
            )

            conn.execute(sa.text(
                f"DELETE FROM public.{tabela} "
                "WHERE barbearia_slug = :tenant"
            ), {"tenant": tenant})

        conn.execute(sa.text("""
            DELETE FROM public.barbearias
            WHERE slug = :tenant
        """), {"tenant": tenant})


def _esperar_bloqueio(engine, pid):
    """Aguarda evidencia real de espera por lock no servidor."""
    prazo = time.monotonic() + 8

    while time.monotonic() < prazo:
        with engine.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            espera = conn.execute(sa.text("""
                SELECT wait_event_type
                FROM pg_stat_activity
                WHERE pid = :pid
            """), {"pid": pid}).scalar_one_or_none()

        if espera == "Lock":
            return

        time.sleep(0.05)

    raise AssertionError(
        "Exclusao nao foi observada aguardando lock."
    )


def test_reserva_primeiro_impede_exclusao_e_preserva_id(engine_pg):
    tenant = "pg-concorrencia-id-" + uuid.uuid4().hex[:16]
    Sessao = sessionmaker(bind=engine_pg)

    try:
        with Sessao() as db:
            empresa = models.Barbearia(
                slug=tenant,
                nome="Homologacao Concorrencia",
                plano_ativo=True,
            )

            servico = models.ServicoBarbearia(
                barbearia_slug=tenant,
                nome="Corte Concorrencia",
                preco=50,
                duracao=30,
            )

            profissional = models.Profissional(
                barbearia_slug=tenant,
                nome="Profissional Concorrencia",
                comissao_tipo="nenhuma",
                comissao_valor=0,
            )

            db.add_all([empresa, servico, profissional])
            db.flush()

            servico_id = servico.id
            profissional_id = profissional.id

            db.add(models.ServicoProfissional(
                barbearia_slug=tenant,
                servico_id=servico_id,
                profissional_id=profissional_id,
            ))

            db.commit()

        inicio = Event()
        pid_exclusao = []
        resultado_exclusao = []

        def excluir_em_outra_conexao():
            with Sessao() as db:
                db.execute(sa.text(
                    "SET LOCAL statement_timeout = '15000ms'"
                ))
                db.execute(sa.text(
                    "SET LOCAL lock_timeout = '12000ms'"
                ))

                pid = db.execute(sa.text(
                    "SELECT pg_backend_pid()"
                )).scalar_one()

                pid_exclusao.append(pid)
                inicio.set()

                try:
                    profissional_service.deletar_profissional(
                        db, profissional_id, tenant
                    )
                    resultado_exclusao.append("excluiu")

                except HTTPException as erro:
                    resultado_exclusao.append(erro.status_code)
                    db.rollback()

        ficha = agendamento_service.FichaAgendamento(
            cliente_nome="Cliente Concorrencia",
            servico="Corte Concorrencia",
            servico_id=servico_id,
            profissional="Profissional Concorrencia",
            profissional_id=profissional_id,
            data=(date.today() + timedelta(days=10)).isoformat(),
            horario=HORARIO,
            valor=50,
            telefone_cliente="81999999999",
        )

        with Sessao() as reserva_db:
            reserva_db.execute(sa.text(
                "SET LOCAL statement_timeout = '15000ms'"
            ))

            # Primeira transacao segura o lock.
            registro = (
                reserva_db.query(models.Profissional)
                .filter(
                    models.Profissional.id == profissional_id,
                    models.Profissional.barbearia_slug == tenant,
                )
                .with_for_update()
                .one()
            )

            assert registro.id == profissional_id

            with ThreadPoolExecutor(max_workers=1) as executor:
                futuro = executor.submit(excluir_em_outra_conexao)

                assert inicio.wait(timeout=5)
                assert len(pid_exclusao) == 1

                try:
                    _esperar_bloqueio(engine_pg, pid_exclusao[0])

                    with patch.object(
                        agendamento_service,
                        "obter_horarios_disponiveis",
                        return_value={
                            "horarios_disponiveis": [HORARIO],
                        },
                    ):
                        agendamento_service.criar_novo_agendamento(
                            reserva_db, tenant, ficha
                        )

                finally:
                    # Sempre libera a transacao antes de aguardar a thread.
                    reserva_db.rollback()

                futuro.result(timeout=15)

        assert resultado_exclusao == [409]

        with engine_pg.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            reservas = conn.execute(sa.text("""
                SELECT id, barbearia_slug,
                       profissional, profissional_id, status
                FROM public.agendamentos
                WHERE barbearia_slug = :tenant
            """), {"tenant": tenant}).all()

            assert len(reservas) == 1
            reserva = reservas[0]

            assert reserva.barbearia_slug == tenant
            assert reserva.profissional == "Profissional Concorrencia"
            assert reserva.profissional_id == profissional_id
            assert reserva.status == "confirmado"

            existente = conn.execute(sa.text("""
                SELECT COUNT(*) FROM public.profissionais
                WHERE barbearia_slug = :tenant AND id = :id
            """), {
                "tenant": tenant,
                "id": profissional_id,
            }).scalar_one()

            assert existente == 1

            eventos = conn.execute(sa.text("""
                SELECT agendamento_id, evento
                FROM public.outbox_push
                WHERE barbearia_slug = :tenant
            """), {"tenant": tenant}).all()

            assert len(eventos) == 1
            assert eventos[0].agendamento_id == reserva.id
            assert eventos[0].evento == "novo_agendamento"

    finally:
        _limpar(engine_pg, tenant)

        with engine_pg.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            for tabela in (
                "agendamentos",
                "profissionais",
                "outbox_push",
                "servico_profissionais",
            ):
                quantidade = conn.execute(sa.text(
                    f"SELECT COUNT(*) FROM public.{tabela} "
                    "WHERE barbearia_slug = :tenant"
                ), {"tenant": tenant}).scalar_one()

                assert quantidade == 0



def test_exclusao_primeiro_impede_reserva_e_outbox(engine_pg):
    tenant = "pg-concorrencia-id-" + uuid.uuid4().hex[:16]
    Sessao = sessionmaker(bind=engine_pg)

    try:
        with Sessao() as db:
            empresa = models.Barbearia(
                slug=tenant,
                nome="Homologacao Exclusao Primeiro",
                plano_ativo=True,
            )

            servico = models.ServicoBarbearia(
                barbearia_slug=tenant,
                nome="Corte Concorrencia",
                preco=50,
                duracao=30,
            )

            profissional = models.Profissional(
                barbearia_slug=tenant,
                nome="Profissional Concorrencia",
                comissao_tipo="nenhuma",
                comissao_valor=0,
            )

            db.add_all([empresa, servico, profissional])
            db.flush()

            servico_id = servico.id
            profissional_id = profissional.id

            db.add(models.ServicoProfissional(
                barbearia_slug=tenant,
                servico_id=servico_id,
                profissional_id=profissional_id,
            ))

            db.commit()

        ficha = agendamento_service.FichaAgendamento(
            cliente_nome="Cliente Concorrencia",
            servico="Corte Concorrencia",
            servico_id=servico_id,
            profissional="Profissional Concorrencia",
            profissional_id=profissional_id,
            data=(date.today() + timedelta(days=10)).isoformat(),
            horario=HORARIO,
            valor=50,
            telefone_cliente="81999999999",
        )

        inicio = Event()
        pid_reserva = []
        resultado_reserva = []

        def reservar_em_outra_conexao():
            with Sessao() as db:
                db.execute(sa.text(
                    "SET LOCAL statement_timeout = '15000ms'"
                ))
                db.execute(sa.text(
                    "SET LOCAL lock_timeout = '12000ms'"
                ))

                pid = db.execute(sa.text(
                    "SELECT pg_backend_pid()"
                )).scalar_one()

                pid_reserva.append(pid)
                inicio.set()

                try:
                    with patch.object(
                        agendamento_service,
                        "obter_horarios_disponiveis",
                        return_value={
                            "horarios_disponiveis": [HORARIO],
                        },
                    ):
                        agendamento_service.criar_novo_agendamento(
                            db, tenant, ficha
                        )

                    resultado_reserva.append("criou")

                except HTTPException as erro:
                    resultado_reserva.append(erro.status_code)
                    db.rollback()

        with Sessao() as exclusao_db:
            exclusao_db.execute(sa.text(
                "SET LOCAL statement_timeout = '15000ms'"
            ))
            exclusao_db.execute(sa.text(
                "SET LOCAL lock_timeout = '5000ms'"
            ))

            # A exclusao segura primeiro o lock do profissional.
            registro = (
                exclusao_db.query(models.Profissional)
                .filter(
                    models.Profissional.id == profissional_id,
                    models.Profissional.barbearia_slug == tenant,
                )
                .with_for_update()
                .one()
            )

            assert registro.id == profissional_id

            with ThreadPoolExecutor(max_workers=1) as executor:
                futuro = executor.submit(reservar_em_outra_conexao)

                try:
                    assert inicio.wait(timeout=5)
                    assert len(pid_reserva) == 1

                    # Confirma que a reserva esta esperando
                    # pelo lock antes de excluir o profissional.
                    _esperar_bloqueio(engine_pg, pid_reserva[0])

                    resultado_exclusao = (
                        profissional_service.deletar_profissional(
                            exclusao_db, profissional_id, tenant
                        )
                    )

                    assert resultado_exclusao is True

                finally:
                    # Garante liberacao do lock em caso de falha.
                    exclusao_db.rollback()

                futuro.result(timeout=15)

        assert resultado_reserva == [404]

        with engine_pg.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            restantes = conn.execute(sa.text("""
                SELECT
                    (SELECT COUNT(*)
                     FROM public.profissionais
                     WHERE barbearia_slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.agendamentos
                     WHERE barbearia_slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.outbox_push
                     WHERE barbearia_slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.servico_profissionais
                     WHERE barbearia_slug = :tenant)
            """), {"tenant": tenant}).one()

            assert tuple(restantes) == (0, 0, 0, 0)

    finally:
        _limpar(engine_pg, tenant)

        with engine_pg.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            restantes = conn.execute(sa.text("""
                SELECT
                    (SELECT COUNT(*)
                     FROM public.barbearias
                     WHERE slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.profissionais
                     WHERE barbearia_slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.agendamentos
                     WHERE barbearia_slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.outbox_push
                     WHERE barbearia_slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.servicos
                     WHERE barbearia_slug = :tenant),
                    (SELECT COUNT(*)
                     FROM public.servico_profissionais
                     WHERE barbearia_slug = :tenant)
            """), {"tenant": tenant}).one()

            assert tuple(restantes) == (0, 0, 0, 0, 0, 0)


def test_advisory_lock_por_id_resiste_a_renomeacao(engine_pg):
    """
    Duas transacoes independentes com o mesmo ID devem
    disputar a mesma chave, mesmo usando nomes distintos.

    Nao insere, altera nem exclui registros.
    """
    Sessao = sessionmaker(bind=engine_pg)

    tenant = "pg-lock-id-" + uuid.uuid4().hex[:16]
    profissional_id = 17
    data_alvo = date.today() + timedelta(days=10)

    inicio = Event()
    pids = []
    resultados = []

    def segunda_transacao():
        with Sessao() as db:
            db.execute(sa.text(
                "SET LOCAL statement_timeout = '15000ms'"
            ))
            db.execute(sa.text(
                "SET LOCAL lock_timeout = '12000ms'"
            ))

            pid = db.execute(sa.text(
                "SELECT pg_backend_pid()"
            )).scalar_one()

            pids.append(pid)
            inicio.set()

            try:
                agendamento_service.agendamento_repository.bloquear_agenda_profissional_dia(
                    db=db,
                    tenant_slug=tenant,
                    profissional_nome="Ana Silva",
                    profissional_id=profissional_id,
                    data_agendamento=data_alvo,
                )

                resultados.append("adquiriu")
            finally:
                db.rollback()

    with Sessao() as primeira:
        primeira.execute(sa.text(
            "SET LOCAL statement_timeout = '15000ms'"
        ))

        primeira.execute(sa.text(
            "SET LOCAL lock_timeout = '5000ms'"
        ))

        agendamento_service.agendamento_repository.bloquear_agenda_profissional_dia(
            db=primeira,
            tenant_slug=tenant,
            profissional_nome="Ana",
            profissional_id=profissional_id,
            data_agendamento=data_alvo,
        )

        with ThreadPoolExecutor(max_workers=1) as executor:
            futuro = executor.submit(segunda_transacao)

            try:
                assert inicio.wait(timeout=5)
                assert len(pids) == 1

                # Evidencia do servidor, nao apenas um atraso.
                _esperar_bloqueio(engine_pg, pids[0])

                # Enquanto o primeiro lock existe,
                # o segundo ainda nao pode ser adquirido.
                assert not futuro.done()
                assert resultados == []

            finally:
                # Liberacao obrigatoria, inclusive em falhas.
                primeira.rollback()

            futuro.result(timeout=15)

    assert resultados == ["adquiriu"]

def test_duas_reservas_simultaneas_mesmo_horario_sem_duplicidade(engine_pg):
    """
    Reserva A segura o lock da linha do profissional.
    Reserva B tenta reservar o mesmo horario em outra conexao.
    A confirma; B deve receber 409 pela disponibilidade real.
    """
    tenant = "pg-reserva-dupla-" + uuid.uuid4().hex[:16]
    Sessao = sessionmaker(bind=engine_pg)
    data_alvo = (date.today() + timedelta(days=10)).isoformat()

    def configurar_timeout(db, *, espera_ms):
        db.execute(sa.text(
            "SET LOCAL statement_timeout = '15000ms'"
        ))
        db.execute(
            sa.text(
                "SELECT set_config('lock_timeout', :limite, true)"
            ),
            {"limite": str(espera_ms) + "ms"},
        )

    try:
        with Sessao() as db:
            empresa = models.Barbearia(
                slug=tenant,
                nome="Homologacao Reserva Dupla",
                plano_ativo=True,
            )
            servico = models.ServicoBarbearia(
                barbearia_slug=tenant,
                nome="Corte Concorrente",
                preco=50,
                duracao=30,
            )
            profissional = models.Profissional(
                barbearia_slug=tenant,
                nome="Profissional Reserva Dupla",
                comissao_tipo="nenhuma",
                comissao_valor=0,
            )

            db.add_all([empresa, servico, profissional])
            db.flush()

            servico_id = servico.id
            profissional_id = profissional.id

            db.add(models.ServicoProfissional(
                barbearia_slug=tenant,
                servico_id=servico_id,
                profissional_id=profissional_id,
            ))

            db.commit()

        def ficha(cliente):
            return agendamento_service.FichaAgendamento(
                cliente_nome=cliente,
                servico="Corte Concorrente",
                servico_id=servico_id,
                profissional="Profissional Reserva Dupla",
                profissional_id=profissional_id,
                data=data_alvo,
                horario=HORARIO,
                valor=50,
                telefone_cliente="81999999999",
            )

        inicio = Event()
        pids = []
        resultados_b = []

        def reserva_b():
            with Sessao() as db:
                configurar_timeout(db, espera_ms=12000)
                pid = db.execute(
                    sa.text("SELECT pg_backend_pid()")
                ).scalar_one()

                pids.append(pid)
                inicio.set()

                try:
                    resposta = agendamento_service.criar_novo_agendamento(
                        db, tenant, ficha("Cliente B")
                    )
                    resultados_b.append(
                        ("criou", resposta.get("id"))
                    )
                except HTTPException as erro:
                    resultados_b.append(
                        ("rejeitado", erro.status_code)
                    )
                    db.rollback()
                finally:
                    db.rollback()

        with Sessao() as primeira:
            configurar_timeout(primeira, espera_ms=5000)

            # A primeira transacao controla o momento
            # em que a segunda pode continuar.
            registro = (
                primeira.query(models.Profissional)
                .filter(
                    models.Profissional.id == profissional_id,
                    models.Profissional.barbearia_slug == tenant,
                )
                .with_for_update()
                .one()
            )

            assert registro.id == profissional_id

            with ThreadPoolExecutor(max_workers=1) as executor:
                futuro = executor.submit(reserva_b)

                try:
                    assert inicio.wait(timeout=5)
                    assert len(pids) == 1

                    # Confirmacao de espera no servidor PostgreSQL.
                    _esperar_bloqueio(engine_pg, pids[0])

                    assert not futuro.done()

                    # Nenhum mock: consulta disponibilidade
                    # e grava agendamento/outbox reais.
                    resultado_a = (
                        agendamento_service.criar_novo_agendamento(
                            primeira, tenant, ficha("Cliente A")
                        )
                    )

                    assert resultado_a["status"] == "confirmado"
                    assert resultado_a["horario"] == HORARIO

                finally:
                    # Libera o bloqueio, mesmo em caso de falha.
                    primeira.rollback()

                futuro.result(timeout=15)

        assert resultados_b == [("rejeitado", 409)]

        with engine_pg.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            reservas = conn.execute(sa.text("""
                SELECT id, cliente_nome, profissional_id,
                       horario, status
                FROM public.agendamentos
                WHERE barbearia_slug = :tenant
            """), {"tenant": tenant}).all()

            assert len(reservas) == 1
            assert reservas[0].cliente_nome == "Cliente A"
            assert reservas[0].profissional_id == profissional_id
            assert reservas[0].horario == HORARIO
            assert reservas[0].status == "confirmado"

            eventos = conn.execute(sa.text("""
                SELECT agendamento_id, evento
                FROM public.outbox_push
                WHERE barbearia_slug = :tenant
            """), {"tenant": tenant}).all()

            assert len(eventos) == 1
            assert eventos[0].agendamento_id == reservas[0].id
            assert eventos[0].evento == "novo_agendamento"

    finally:
        _limpar(engine_pg, tenant)

        with engine_pg.connect() as conn:
            conn.execute(sa.text("SET TRANSACTION READ ONLY"))

            for tabela in (
                "barbearias",
                "profissionais",
                "servicos",
                "agendamentos",
                "outbox_push",
                "servico_profissionais",
            ):
                coluna = (
                    "slug" if tabela == "barbearias"
                    else "barbearia_slug"
                )

                quantidade = conn.execute(sa.text(
                    f"SELECT COUNT(*) FROM public.{tabela} "
                    f"WHERE {coluna} = :tenant"
                ), {"tenant": tenant}).scalar_one()

                assert quantidade == 0
