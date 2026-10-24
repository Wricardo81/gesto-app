"""Concorrencia da conversao da fila em PostgreSQL de homologacao.

Usa o engine_pg existente, que valida host, banco e revisao.
O servico central e simulado: nenhuma reserva real e criada.
"""

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Event, Lock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

import models
from main import app
from routers import fila_espera_router
import os

import sqlalchemy as sa
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool
from test_http_fila_espera import cabecalho



@pytest.fixture
def engine_pg():
    endereco = os.environ.get("BITSAGENDA_TEST_DATABASE_URL")

    if not endereco:
        pytest.skip("URL de homologacao nao configurada.")

    url = make_url(endereco)

    esperado = (
        "postgresql+psycopg",
        "postgres",
        "127.0.0.1",
        5432,
        "bitsagenda_homolog_22f22",
    )

    recebido = (
        url.drivername,
        url.username,
        url.host,
        url.port,
        url.database,
    )

    assert recebido == esperado, (
        "Destino PostgreSQL diferente da homologacao permitida."
    )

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
                "bitsagenda_homolog_22f22",
                "postgres",
                "127.0.0.1",
                5432,
                False,
            )

            assert identidade[5] // 10000 == 18

            revisoes = conn.execute(sa.text("""
                SELECT version_num
                FROM public.alembic_version
            """)).scalars().all()

            assert revisoes == ["f22a10b2026i"], (
                "Revisao Alembic inesperada: " + repr(revisoes)
            )

            tabela = conn.execute(sa.text("""
                SELECT to_regclass('public.fila_espera')
            """)).scalar_one()

            assert tabela is not None, (
                "Tabela fila_espera ausente."
            )

            assert conn.execute(sa.text(
                "SHOW transaction_read_only"
            )).scalar_one() == "on"

            conn.rollback()

        yield engine

    finally:
        engine.dispose()

def test_duas_conversoes_mesmo_item_nao_duplicam(engine_pg, monkeypatch):
    tenant = "pg-fila-concorrencia-" + uuid.uuid4().hex[:16]
    Sessao = sessionmaker(bind=engine_pg)

    inicio_primeira = Event()
    liberar_primeira = Event()
    inicio_segunda = Event()
    segunda_no_servico = Event()
    trava = Lock()
    chamadas = []
    data_alvo = (date.today() + timedelta(days=10)).isoformat()

    def override_get_db():
        with Sessao() as db:
            yield db

    def criar_fake(db, tenant_slug, dados, commit=True):
        with trava:
            numero = len(chamadas) + 1
            chamadas.append(numero)

        if numero == 1:
            inicio_primeira.set()
            assert liberar_primeira.wait(timeout=10)
        else:
            segunda_no_servico.set()

        return {
            "id": 9200 + numero,
            "status": "confirmado",
        }

    def converter(client, item_id, *, segunda=False):
        if segunda:
            inicio_segunda.set()

        return client.post(
            f"/api/{tenant}/admin/fila-espera/{item_id}/agendar",
            headers=cabecalho(
                tenant_slug=tenant,
                permissoes=["gerenciar_fila_espera"],
            ),
            json={
                "data": data_alvo,
                "horario": "10:30",
                "profissional": "Ana",
            },
        )

    overrides_anteriores = dict(app.dependency_overrides)

    try:
        with Sessao() as db:
            item = models.FilaEspera(
                barbearia_slug=tenant,
                cliente_nome="Cliente Concorrencia",
                telefone_cliente="81999999999",
                servico="Corte",
                profissional_preferido="Ana",
                data_desejada=date.fromisoformat(data_alvo),
                periodo_preferido="qualquer",
                prioridade="normal",
                status="aguardando",
                origem="teste_concorrencia",
            )
            db.add(item)
            db.commit()
            db.refresh(item)
            item_id = item.id

        app.dependency_overrides[
            fila_espera_router.get_db
        ] = override_get_db

        monkeypatch.setattr(
            fila_espera_router.agendamento_service,
            "criar_novo_agendamento",
            criar_fake,
        )

        with TestClient(app) as client:
            with ThreadPoolExecutor(max_workers=2) as executor:
                primeira = executor.submit(converter, client, item_id)

                try:
                    assert inicio_primeira.wait(timeout=5)

                    segunda = executor.submit(
                        converter,
                        client,
                        item_id,
                        segunda=True,
                    )
                    assert inicio_segunda.wait(timeout=5)

                    # Na implementacao sem bloqueio, a segunda
                    # requisicao tambem alcanca o servico central.
                    # Numa implementacao protegida, ela devera
                    # aguardar a primeira concluir.
                    segunda_no_servico.wait(timeout=1)

                finally:
                    liberar_primeira.set()

                resposta_a = primeira.result(timeout=15)
                resposta_b = segunda.result(timeout=15)

        codigos = sorted([
            resposta_a.status_code,
            resposta_b.status_code,
        ])

        assert codigos == [201, 409], (
            resposta_a.text,
            resposta_b.text,
        )
        assert len(chamadas) == 1

        with Sessao() as db:
            item = db.get(models.FilaEspera, item_id)
            assert item is not None
            assert item.status == "agendado"

    finally:
        liberar_primeira.set()
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides_anteriores)

        # Exclui somente os itens do tenant temporario.
        # Uma falha de criacao da tabela nao deve mascarar
        # o erro original do teste.
        with engine_pg.begin() as conn:
            conn.execute(sa.text(
                "SET LOCAL statement_timeout = '15000ms'"
            ))

            conn.execute(sa.text(
                "SET LOCAL lock_timeout = '5000ms'"
            ))

            tabela = conn.execute(sa.text(
                "SELECT to_regclass('public.fila_espera')"
            )).scalar_one()

            if tabela is not None:
                conn.execute(
                    sa.text(
                        "DELETE FROM public.fila_espera "
                        "WHERE barbearia_slug = :tenant"
                    ),
                    {"tenant": tenant},
                )
