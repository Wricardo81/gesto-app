"""Concorrencia no consumo de token de confirmacao."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Barrier

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services.confirmacao_email_cliente_service import (
    emitir_token_confirmacao_email,
    confirmar_email_cliente,
    agora_utc,
)


def test_duas_confirmacoes_simultaneas_consumem_token_uma_vez(
    tmp_path,
):
    banco = tmp_path / "confirmacao_concorrencia.sqlite"

    engine = create_engine(
        f"sqlite:///{banco.as_posix()}",
        connect_args={
            "check_same_thread": False,
            "timeout": 10,
        },
    )

    ContaClienteFinal.__table__.create(bind=engine)
    TokenConfirmacaoEmailCliente.__table__.create(bind=engine)

    try:
        with Session(engine) as db:
            momento = agora_utc()

            conta = ContaClienteFinal(
                nome="Cliente Teste",
                email="cliente@example.com",
                telefone="81999999999",
                senha_hash="hash-ficticio",
                ativo=True,
                criado_em=momento,
                atualizado_em=momento,
            )

            db.add(conta)
            db.commit()
            db.refresh(conta)

            conta_id = conta.id

            token = emitir_token_confirmacao_email(
                db=db,
                conta_id=conta_id,
            )

        barreira = Barrier(2)

        def confirmar():
            with Session(engine) as db:
                barreira.wait(timeout=10)

                return confirmar_email_cliente(
                    db=db,
                    token=token,
                )

        with ThreadPoolExecutor(max_workers=2) as executor:
            futuros = [
                executor.submit(confirmar)
                for _ in range(2)
            ]

            resultados = [
                futuro.result(timeout=20)
                for futuro in futuros
            ]

        assert sorted(resultados) == [False, True]

        with Session(engine) as db:
            conta = db.get(ContaClienteFinal, conta_id)

            assert conta.email_confirmado_em is not None

            registros = db.query(
                TokenConfirmacaoEmailCliente
            ).all()

            assert len(registros) == 1
            assert registros[0].utilizado_em is not None

    finally:
        engine.dispose()
