import ast
import asyncio
import os
import runpy
import threading
import time
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session

import models


BANCO = "bits_stripe_concorrencia_teste"
EVENTO = "evt_bits_stripe_integracao_510"
ASSINATURA = "sub_bits_integracao_510"
CLIENTE = "cus_bits_integracao_510"
CHECKOUT = "cs_bits_integracao_510"

ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers" / "assinatura_stripe_router.py"
)
CARREGADOR = (
    Path(__file__).resolve().parent
    / "test_stripe_webhook_idempotencia_comportamental.py"
)


@pytest.mark.skipif(
    os.environ.get("BITS_STRIPE_PG_CONCURRENCY") != "1",
    reason="Teste PostgreSQL real exige ativacao explicita.",
)
def test_duas_reentregas_reais_sao_recuperada_e_duplicada():
    senha = os.environ.get("PGPASSWORD")
    diretorio = os.environ.get("BITS_STRIPE_TEST_DATA")

    assert senha, "Credencial de testes nao fornecida."
    assert diretorio, "Diretorio esperado nao informado."

    url = URL.create(
        "postgresql+psycopg2",
        username="bits_teste_admin",
        password=senha,
        host="127.0.0.1",
        port=55432,
        database=BANCO,
    )

    engine = create_engine(
        url,
        connect_args={
            "connect_timeout": 5,
            "options": "-c lock_timeout=12000",
            "application_name": "bits_stripe_pytest_concorrencia",
        },
        pool_size=5,
        max_overflow=0,
    )

    bloqueio_a = threading.Event()
    tentativa_b = threading.Event()
    liberar_a = threading.Event()

    resultados = {}
    contadores = {
        "A": {"stripe": 0, "empresa": 0},
        "B": {"stripe": 0, "empresa": 0},
    }
    threads = []

    def conferir_dados(db, status):
        empresas = db.query(models.Barbearia).all()
        eventos = db.query(models.EventoStripeRecebido).all()

        assert len(empresas) == 1
        assert len(eventos) == 1

        empresa = empresas[0]
        evento = eventos[0]

        assert empresa.id == 1
        assert empresa.stripe_subscription_id == ASSINATURA
        assert empresa.stripe_customer_id == CLIENTE
        assert empresa.stripe_checkout_session_id == CHECKOUT
        assert empresa.status_assinatura == "ativa"

        assert evento.stripe_event_id == EVENTO
        assert evento.tipo_evento == "customer.subscription.updated"
        assert evento.status == status
        return evento

    def carregar_helper():
        arvore = ast.parse(
            ROUTER.read_text(encoding="utf-8-sig")
        )
        funcoes = [
            no for no in arvore.body
            if isinstance(no, ast.FunctionDef)
            and no.name == "bloquear_barbearia_stripe"
        ]
        assert len(funcoes) == 1

        ambiente = {"models": models}
        exec(
            compile(
                ast.fix_missing_locations(
                    ast.Module(body=funcoes, type_ignores=[])
                ),
                str(ROUTER),
                "exec",
            ),
            ambiente,
        )
        return ambiente["bloquear_barbearia_stripe"]

    def executar(nome, carregar, helper, requisicao):
        try:
            evento = {
                "id": EVENTO,
                "type": "customer.subscription.updated",
                "created": 1790000000,
                "data": {
                    "object": {
                        "id": ASSINATURA,
                        "customer": CLIENTE,
                        "metadata": {"barbearia_id": "1"},
                        "status": "active",
                    }
                },
            }

            def efeito_proibido(*args, **kwargs):
                raise AssertionError("Efeito financeiro inesperado.")

            webhook = carregar(evento, efeito_proibido)

            def stripe_simulada(
                *, subscription_id, barbearia_id, customer_id
            ):
                contadores[nome]["stripe"] += 1
                assert subscription_id == ASSINATURA
                assert barbearia_id == 1
                assert customer_id == CLIENTE
                return {
                    "id": ASSINATURA,
                    "customer": CLIENTE,
                    "metadata": {"barbearia_id": "1"},
                    "status": "active",
                }

            def bloquear(db, barbearia_id):
                contadores[nome]["empresa"] += 1
                assert contadores[nome]["stripe"] == 1

                if nome == "B":
                    resultados["pid_b"] = db.execute(
                        text("SELECT pg_backend_pid()")
                    ).scalar_one()
                    tentativa_b.set()
                    return helper(db, barbearia_id)

                empresa = helper(db, barbearia_id)
                assert empresa is not None
                bloqueio_a.set()
                assert liberar_a.wait(15), "Liberacao de A ausente."
                return empresa

            webhook.__globals__[
                "obter_assinatura_stripe_validada"
            ] = stripe_simulada
            webhook.__globals__[
                "bloquear_barbearia_stripe"
            ] = bloquear

            with Session(engine) as db:
                try:
                    resultados[nome] = asyncio.run(
                        webhook(
                            requisicao(),
                            stripe_signature="assinatura-simulada",
                            db=db,
                        )
                    )
                except Exception:
                    db.rollback()
                    raise
        except Exception as erro:
            resultados[nome] = ("erro", repr(erro))

    try:
        # Nenhuma escrita antes de confirmar o cluster exato.
        with engine.connect() as conn:
            identidade = conn.execute(text("""
                SELECT current_database(),
                       current_user,
                       host(inet_server_addr()),
                       inet_server_port(),
                       current_setting('server_version_num'),
                       current_setting('data_directory')
            """)).one()

            assert identidade[:4] == (
                BANCO, "bits_teste_admin", "127.0.0.1", 55432
            )
            assert 180000 <= int(identidade[4]) < 190000
            assert (
                os.path.normcase(os.path.abspath(identidade[5]))
                == os.path.normcase(os.path.abspath(diretorio))
            )

            tabelas = set(conn.execute(text("""
                SELECT tablename FROM pg_catalog.pg_tables
                WHERE schemaname = 'public'
            """)).scalars())

            assert tabelas == {
                "barbearias",
                "eventos_stripe_recebidos",
                "stripe_event_lock_probe",
            }

        # Prepara exclusivamente o evento ficticio conhecido.
        with Session(engine) as db:
            evento = conferir_dados(db, "processado")
            assert evento.processado_em is not None

            evento = (
                db.query(models.EventoStripeRecebido)
                .filter_by(stripe_event_id=EVENTO)
                .with_for_update()
                .populate_existing()
                .one()
            )
            assert evento.status == "processado"
            evento.status = "adiado"
            evento.processado_em = None
            db.commit()

        ferramentas = runpy.run_path(str(CARREGADOR))
        carregar = ferramentas["carregar_webhook"]
        requisicao = ferramentas["RequisicaoSimulada"]
        helper = carregar_helper()

        primeira = threading.Thread(
            target=executar,
            args=("A", carregar, helper, requisicao),
            daemon=True,
        )
        threads.append(primeira)
        primeira.start()
        assert bloqueio_a.wait(8), "A nao adquiriu bloqueio."

        segunda = threading.Thread(
            target=executar,
            args=("B", carregar, helper, requisicao),
            daemon=True,
        )
        threads.append(segunda)
        segunda.start()
        assert tentativa_b.wait(8), "B nao tentou bloqueio."

        # Comprova a espera no servidor, nao apenas no Python.
        espera = False
        limite = time.monotonic() + 7

        while time.monotonic() < limite:
            with engine.connect() as conn:
                linha = conn.execute(text("""
                    SELECT wait_event_type
                    FROM pg_stat_activity
                    WHERE pid = :pid AND datname = :banco
                """), {
                    "pid": resultados["pid_b"],
                    "banco": BANCO,
                }).first()

            if linha and linha[0] == "Lock":
                espera = True
                break

            if "B" in resultados:
                break
            time.sleep(0.1)

        assert espera, "Espera PostgreSQL nao comprovada."
        assert "B" not in resultados

        liberar_a.set()

        for thread in threads:
            thread.join(15)

        assert all(not thread.is_alive() for thread in threads)
        assert resultados["A"] == {
            "recebido": True, "recuperado": True
        }
        assert resultados["B"] == {
            "recebido": True, "duplicado": True
        }
        assert contadores == {
            "A": {"stripe": 1, "empresa": 1},
            "B": {"stripe": 1, "empresa": 1},
        }

        with Session(engine) as db:
            evento = conferir_dados(db, "processado")
            assert evento.processado_em is not None

    finally:
        liberar_a.set()
        for thread in threads:
            thread.join(18)
        engine.dispose()
        assert all(not thread.is_alive() for thread in threads), (
            "Threads concorrentes ainda ativas."
        )
