import sys
from pathlib import Path

from sqlalchemy import inspect


BACKEND_DIR = Path(__file__).resolve().parents[1]

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(
        0,
        str(BACKEND_DIR),
    )


import models
from database import engine


# ==========================================================
# CRIAR_TABELAS_ESTOQUE_V1
# ==========================================================


TABELAS = [
    models.ProdutoEstoque.__table__,
    models.MovimentacaoEstoque.__table__,
]


def main() -> int:
    for tabela in TABELAS:
        tabela.create(
            bind=engine,
            checkfirst=True,
        )

        print(
            f"Tabela {tabela.name} pronta."
        )

    inspector = inspect(engine)

    nomes = set(
        inspector.get_table_names()
    )

    esperadas = {
        "estoque_produtos",
        "estoque_movimentacoes",
    }

    ausentes = (
        esperadas
        - nomes
    )

    if ausentes:
        raise RuntimeError(
            "Tabelas de estoque ausentes: "
            + ", ".join(
                sorted(ausentes)
            )
        )

    print(
        "Todas as tabelas de estoque "
        "foram verificadas."
    )

    for nome in sorted(esperadas):
        colunas = [
            coluna["name"]
            for coluna in inspector.get_columns(
                nome
            )
        ]

        print(
            f"{nome}: "
            + ", ".join(colunas)
        )

    return 0


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
