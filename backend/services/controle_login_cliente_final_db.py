"""Controle transacional de tentativas de login do cliente final."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from models import LimiteLoginClienteFinal
from services.limite_login_cliente_final_service import (
    MAX_TENTATIVAS,
    JANELA_MINUTOS,
    BLOQUEIO_MINUTOS,
)


def agora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _garantir_registro(db, chave_hash, momento):
    tabela = LimiteLoginClienteFinal.__table__
    dialeto = db.get_bind().dialect.name

    if dialeto == "postgresql":
        comando = pg_insert(tabela)
    elif dialeto == "sqlite":
        comando = sqlite_insert(tabela)
    else:
        raise RuntimeError(
            "Banco nao suportado pelo controle de login."
        )

    comando = comando.values(
        chave_hash=chave_hash,
        janela_inicio=momento,
        tentativas=0,
        bloqueado_ate=None,
    ).on_conflict_do_nothing(
        index_elements=["chave_hash"]
    )

    db.execute(comando)


def registrar_tentativa_login(
    *,
    db,
    chave_hash: str,
    momento: datetime | None = None,
) -> dict:
    """Registra tentativa antes da verificacao da senha.

    PostgreSQL serializa atualizacoes da mesma chave usando
    SELECT FOR UPDATE. SQLite e usado apenas em testes locais.
    """

    if (
        not isinstance(chave_hash, str)
        or len(chave_hash) != 64
        or any(c not in "0123456789abcdef" for c in chave_hash)
    ):
        raise ValueError("Chave de limite invalida.")

    momento = momento or agora_utc()

    try:
        _garantir_registro(db, chave_hash, momento)

        registro = (
            db.query(LimiteLoginClienteFinal)
            .filter(
                LimiteLoginClienteFinal.chave_hash == chave_hash
            )
            .with_for_update()
            .one()
        )

        if (
            registro.bloqueado_ate is not None
            and momento < registro.bloqueado_ate
        ):
            resultado = {
                "permitido": False,
                "bloqueado_ate": registro.bloqueado_ate,
                "tentativas": registro.tentativas,
            }

        else:
            janela_expirada = (
                momento >= registro.janela_inicio
                + timedelta(minutes=JANELA_MINUTOS)
            )

            if janela_expirada:
                registro.janela_inicio = momento
                registro.tentativas = 0
                registro.bloqueado_ate = None

            if registro.tentativas >= MAX_TENTATIVAS:
                registro.bloqueado_ate = momento + timedelta(
                    minutes=BLOQUEIO_MINUTOS
                )

                resultado = {
                    "permitido": False,
                    "bloqueado_ate": registro.bloqueado_ate,
                    "tentativas": registro.tentativas,
                }

            else:
                registro.tentativas += 1

                resultado = {
                    "permitido": True,
                    "bloqueado_ate": None,
                    "tentativas": registro.tentativas,
                }

        db.commit()
        return resultado

    except Exception:
        db.rollback()
        raise


def limpar_tentativas_login(*, db, chave_hash: str) -> None:
    """Limpa contador apos autenticacao bem-sucedida."""

    try:
        (
            db.query(LimiteLoginClienteFinal)
            .filter(
                LimiteLoginClienteFinal.chave_hash == chave_hash
            )
            .delete(synchronize_session=False)
        )
        db.commit()

    except Exception:
        db.rollback()
        raise
