import runpy
from pathlib import Path

from fastapi import HTTPException


BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_recuperacao_evento_fora_ordem.py"
)


def ferramentas():
    contexto = runpy.run_path(str(BASE))

    return (
        contexto["preparar"],
        contexto["evento_assinatura_nova"],
        contexto["entregar_evento"],
        contexto["consultar_registro"],
    )


def test_evento_antecipado_deve_ficar_adiado():
    preparar, criar_evento, entregar_evento, consultar = ferramentas()

    empresa, engine, db, criar, carregar, entregar = preparar()

    try:
        entregar_evento(
            carregar,
            entregar,
            db,
            criar_evento(),
        )

        registro = consultar(db)

        assert registro.status == "adiado", (
            "Atualizacao nao aplicada nao pode ser "
            "classificada como processada."
        )

        assert registro.processado_em is None
    finally:
        db.close()
        engine.dispose()


def test_adiamento_nao_modifica_assinatura_vigente():
    preparar, criar_evento, entregar_evento, consultar = ferramentas()

    empresa, engine, db, criar, carregar, entregar = preparar()

    try:
        entregar_evento(
            carregar,
            entregar,
            db,
            criar_evento(),
        )

        assert empresa.stripe_subscription_id == "sub_antiga"
        assert empresa.status_assinatura == "checkout_criado"
        assert empresa.status_pagamento == "pendente"
        assert empresa.plano_ativo is False

        assert consultar(db).status == "adiado"
    finally:
        db.close()
        engine.dispose()


def test_reentrega_antes_da_autorizacao_nao_conclui_evento():
    preparar, criar_evento, entregar_evento, consultar = ferramentas()

    empresa, engine, db, criar, carregar, entregar = preparar()

    try:
        evento = criar_evento()

        entregar_evento(
            carregar,
            entregar,
            db,
            evento,
        )

        # A reentrega pode ser rejeitada temporariamente
        # enquanto falta autorizacao de vinculo.
        try:
            resposta = entregar_evento(
                carregar,
                entregar,
                db,
                evento,
            )
        except HTTPException as erro:
            assert erro.status_code == 503
        else:
            assert resposta.get("duplicado") is not True, (
                "Evento adiado nao deve ser tratado "
                "como definitivamente processado."
            )

        assert empresa.stripe_subscription_id == "sub_antiga"
        assert empresa.plano_ativo is False
        assert consultar(db).status == "adiado"
    finally:
        db.close()
        engine.dispose()
