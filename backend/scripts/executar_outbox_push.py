import argparse
import json
import sys

from datetime import UTC, datetime
from pathlib import Path
from time import perf_counter
from uuid import uuid4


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

from services import push_notification_service
from services import push_outbox_service


STATUS_HEALTHY = "healthy"
STATUS_PARTIAL = "partial"
STATUS_FATAL = "fatal"

EXIT_OK = 0
EXIT_FATAL = 2


def criar_entregador(
    db,
):
    def entregador(
        evento,
        payload,
    ):
        return (
            push_notification_service
            .entregar_evento_outbox_push(
                db,
                evento,
                payload,
            )
        )

    return entregador


def classificar_status_operacional(
    resultado: dict,
) -> str:
    falhas = int(
        resultado.get(
            "falhas",
            0,
        )
        or 0
    )

    if falhas > 0:
        return STATUS_PARTIAL

    return STATUS_HEALTHY


def executar_outbox_push(
    *,
    limite: int = 50,
    session_factory=SessaoLocal,
) -> dict:
    db = session_factory()

    try:
        entregador = criar_entregador(
            db
        )

        resultado = (
            push_outbox_service
            .processar_lote_outbox(
                db,
                entregador=entregador,
                limite=limite,
            )
        )

        return {
            "executor":
                "push_outbox",

            "status_operacional":
                classificar_status_operacional(
                    resultado
                ),

            "limite":
                limite,

            **resultado,
        }

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def montar_resultado_fatal(
    erro: Exception,
) -> dict:
    return {
        "executor":
            "push_outbox",

        "status_operacional":
            STATUS_FATAL,

        "erro_tipo":
            type(
                erro
            ).__name__,

        "status_code":
            500,

        "erro":
            str(
                erro
            )
            or (
                "Falha interna no executor "
                "da Outbox Push."
            ),
    }


def adicionar_metadados_operacionais(
    dados: dict,
    *,
    inicio_monotonic: float,
    execucao_id: str,
    executado_em=None,
) -> dict:
    fim_monotonic = perf_counter()

    duracao_ms = max(
        0.0,
        (
            fim_monotonic
            - inicio_monotonic
        )
        * 1000,
    )

    momento = (
        executado_em
        or datetime.now(
            UTC
        )
    )

    return {
        **dados,

        "execucao_id":
            str(
                execucao_id
            ),

        "executado_em_utc":
            momento.isoformat(),

        "duracao_ms":
            round(
                duracao_ms,
                3,
            ),
    }


def imprimir_json(
    dados: dict,
    *,
    arquivo=None,
):
    print(
        json.dumps(
            dados,
            ensure_ascii=False,
            sort_keys=True,
        ),
        file=(
            arquivo
            or sys.stdout
        ),
    )


def main(
    argv=None,
) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Processa um lote recuperavel "
            "da Outbox Push."
        )
    )

    parser.add_argument(
        "--limite",
        type=int,
        default=50,
        help=(
            "Quantidade maxima de eventos "
            "a processar. Padrao: 50."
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
        resultado = executar_outbox_push(
            limite=args.limite
        )

    except Exception as erro:
        fatal = montar_resultado_fatal(
            erro
        )

        fatal = adicionar_metadados_operacionais(
            fatal,
            inicio_monotonic=
                inicio_monotonic,
            execucao_id=
                execucao_id,
        )

        imprimir_json(
            fatal,
            arquivo=sys.stderr,
        )

        return EXIT_FATAL

    resultado = adicionar_metadados_operacionais(
        resultado,
        inicio_monotonic=
            inicio_monotonic,
        execucao_id=
            execucao_id,
    )

    imprimir_json(
        resultado
    )

    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
