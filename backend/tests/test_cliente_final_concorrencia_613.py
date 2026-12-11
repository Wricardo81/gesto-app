
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from sqlalchemy import (
    create_engine,
    event,
    insert,
    select,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import NullPool

from cliente_final_uso_unico_rascunho_608 import (
    usos_608,
)


@pytest.fixture
def ambiente_613(tmp_path):
    caminho = tmp_path / "concorrencia_613.sqlite3"

    engine = create_engine(
        "sqlite+pysqlite:///" + caminho.as_posix(),
        poolclass=NullPool,
        connect_args={
            "timeout": 15,
            "check_same_thread": False,
        },
    )

    assert engine.dialect.name == "sqlite"
    assert caminho.parent == tmp_path

    @event.listens_for(engine, "connect")
    def configurar_sqlite(conexao, _):
        cursor = conexao.cursor()
        cursor.execute("PRAGMA busy_timeout=15000")
        cursor.close()

    usos_608.create(bind=engine)

    try:
        yield engine
    finally:
        engine.dispose()


def inserir(db, nonce, conta_id=1):
    db.execute(
        insert(usos_608).values(
            nonce_hash=nonce,
            conta_cliente_id=conta_id,
            versao_documento="teste-613",
        )
    )


def listar(engine):
    with Session(engine) as db:
        return db.execute(
            select(usos_608.c.nonce_hash)
        ).scalars().all()


def test_613_conexoes_independentes_rejeitam_duplicata(
    ambiente_613,
):
    engine = ambiente_613
    nonce = "a" * 64

    with Session(engine) as db:
        with db.begin():
            inserir(db, nonce)

    with Session(engine) as db:
        with pytest.raises(IntegrityError):
            with db.begin():
                inserir(db, nonce)

    assert listar(engine) == [nonce]


def test_613_rollback_libera_nonce_em_outra_conexao(
    ambiente_613,
):
    engine = ambiente_613
    nonce = "b" * 64

    with Session(engine) as db:
        with pytest.raises(RuntimeError):
            with db.begin():
                inserir(db, nonce)
                raise RuntimeError("Falha simulada")

    assert listar(engine) == []

    with Session(engine) as db:
        with db.begin():
            inserir(db, nonce)

    assert listar(engine) == [nonce]


def test_613_duas_tentativas_simultaneas(
    ambiente_613,
):
    engine = ambiente_613
    nonce = "c" * 64
    barreira = Barrier(2, timeout=10)

    def tentar_inserir(_):
        with Session(engine) as db:
            barreira.wait()

            try:
                with db.begin():
                    inserir(db, nonce)

                return "confirmado"
            except IntegrityError:
                db.rollback()
                return "duplicado"

    with ThreadPoolExecutor(max_workers=2) as executor:
        resultados = list(
            executor.map(tentar_inserir, (1, 2))
        )

    assert sorted(resultados) == [
        "confirmado",
        "duplicado",
    ]

    assert listar(engine) == [nonce]
