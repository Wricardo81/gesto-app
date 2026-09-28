import argparse
import sys
from pathlib import Path
from time import perf_counter
from uuid import uuid4


from fastapi import HTTPException


BACKEND_DIR = Path(
    __file__
).resolve().parents[1]


if str(
    BACKEND_DIR
) not in sys.path:
    sys.path.insert(
        0,
        str(
            BACKEND_DIR
        ),
    )


from database import SessaoLocal
from settings import settings

from services import (
    lembrete_whatsapp_service,
)

from scripts import (
    executar_outbox_whatsapp
    as outbox_executor,
)


EXECUTOR = "whatsapp_notifications"


def obter_modo_transporte() -> str:
    return str(
        settings.whatsapp_transport_mode
        or ""
    ).strip().lower()


def enfileirar_lembretes(
    *,
    session_factory=SessaoLocal,
    agora=None,
    simular: bool = False,
) -> dict:
    db = session_factory()

    try:
        return (
            lembrete_whatsapp_service
            .enfileirar_lembretes_24h(
                db,
                agora=agora,
                simular=simular,
            )
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def executar_ciclo_notificacoes(
    *,
    limite: int = 50,
    processar_outbox: bool = False,
    permitir_meta: bool = False,
    simular: bool = False,
    session_factory=SessaoLocal,
    transporte=None,
    agora=None,
) -> dict:
    modo = obter_modo_transporte()

    if (
        simular
        and processar_outbox
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "Modo de simulacao nao pode "
                "processar a outbox."
            ),
        )

    if processar_outbox:
        (
            outbox_executor
            .validar_modo_transporte_executor(
                permitir_meta=permitir_meta,
            )
        )

    resultado_lembretes = enfileirar_lembretes(
        session_factory=session_factory,
        agora=agora,
        simular=simular,
    )

    resultado_outbox = None

    if processar_outbox:
        resultado_outbox = (
            outbox_executor
            .executar_outbox_whatsapp(
                limite=limite,
                session_factory=session_factory,
                transporte=transporte,
            )
        )

    status_operacional = (
        outbox_executor.STATUS_HEALTHY
    )

    if resultado_outbox is not None:
        status_operacional = str(
            resultado_outbox.get(
                "status_operacional",
                outbox_executor.STATUS_HEALTHY,
            )
        )

    return {
        "executor":
            EXECUTOR,

        "status_operacional":
            status_operacional,

        "modo_transporte":
            modo,

        "simulacao":
            bool(
                simular
            ),

        "processou_outbox":
            bool(
                processar_outbox
            ),

        "limite_outbox":
            limite,

        "lembretes":
            resultado_lembretes,

        "outbox":
            resultado_outbox,
    }


def main(
    argv=None,
) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Executa o ciclo de notificacoes "
            "WhatsApp. Por padrao somente "
            "enfileira lembretes; a outbox "
            "exige --processar-outbox."
        )
    )

    parser.add_argument(
        "--limite",
        type=int,
        default=50,
        help=(
            "Quantidade maxima de mensagens "
            "da outbox a processar. Padrao: 50."
        ),
    )

    parser.add_argument(
        "--processar-outbox",
        action="store_true",
        help=(
            "Alem de gerar lembretes, processa "
            "a outbox. Sem esta flag nenhum "
            "transporte e chamado."
        ),
    )

    parser.add_argument(
        "--permitir-meta",
        action="store_true",
        help=(
            "Libera transporte Meta somente "
            "quando --processar-outbox tambem "
            "for informado."
        ),
    )

    parser.add_argument(
        "--simular",
        action="store_true",
        help=(
            "Avalia candidatos e regras sem "
            "criar mensagens na outbox. "
            "Incompativel com --processar-outbox."
        ),
    )

    args = parser.parse_args(
        argv
    )

    inicio_monotonic = perf_counter()

    execucao_id = str(
        uuid4()
    )

    try:
        resultado = executar_ciclo_notificacoes(
            limite=args.limite,
            processar_outbox=(
                args.processar_outbox
            ),
            permitir_meta=(
                args.permitir_meta
            ),
            simular=(
                args.simular
            ),
        )

    except Exception as erro:
        fatal = (
            outbox_executor
            .montar_resultado_fatal(
                erro
            )
        )

        fatal["executor"] = EXECUTOR

        fatal["simulacao"] = bool(
            args.simular
        )

        fatal = (
            outbox_executor
            .adicionar_metadados_operacionais(
                fatal,
                inicio_monotonic=
                    inicio_monotonic,
                execucao_id=
                    execucao_id,
            )
        )

        outbox_executor.imprimir_json(
            fatal,
            arquivo=sys.stderr,
        )

        return outbox_executor.EXIT_FATAL

    resultado = (
        outbox_executor
        .adicionar_metadados_operacionais(
            resultado,
            inicio_monotonic=
                inicio_monotonic,
            execucao_id=
                execucao_id,
        )
    )

    outbox_executor.imprimir_json(
        resultado
    )

    return outbox_executor.EXIT_OK


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
