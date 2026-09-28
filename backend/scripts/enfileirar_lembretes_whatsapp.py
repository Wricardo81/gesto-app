import json
import sys
from pathlib import Path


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

from services import (
    lembrete_whatsapp_service
)


def executar() -> dict:
    db = SessaoLocal()

    try:
        return (
            lembrete_whatsapp_service
            .enfileirar_lembretes_24h(
                db
            )
        )

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def main() -> int:
    resultado = executar()

    print(
        json.dumps(
            resultado,
            ensure_ascii=False,
            sort_keys=True,
        )
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
