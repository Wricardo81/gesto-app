"""
Atualizacao condicional da reserva de checkout Stripe.

BITSAGENDA_STRIPE_RESERVA_CAS_V1

Constroi SQL sem executar operacoes externas.

Apenas a tentativa ainda vigente, no estado reservado
e sem sessao vinculada, pode registrar uma sessao Stripe.

O servico transacional futuro devera conferir RETURNING
e confirmar commit antes de reconhecer o registro.
"""

from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.exc import SQLAlchemyError


def montar_update_sessao_reserva_checkout(
    *,
    tabela,
    barbearia_id,
    tentativa_id,
    sessao_id,
    agora_utc,
):
    if getattr(tabela, "name", None) != "stripe_checkout_reservas":
        raise ValueError("Tabela de reserva invalida.")

    obrigatorias = {
        "barbearia_id",
        "tentativa_id",
        "estado",
        "stripe_checkout_session_id",
        "atualizado_em",
    }

    if not obrigatorias.issubset(set(tabela.c.keys())):
        raise ValueError("Colunas da reserva incompletas.")

    if (
        not isinstance(barbearia_id, int)
        or isinstance(barbearia_id, bool)
        or barbearia_id <= 0
    ):
        raise ValueError("Empresa invalida.")

    tentativa = str(tentativa_id or "").strip()
    sessao = str(sessao_id or "").strip()

    if (
        not tentativa
        or len(tentativa) > 64
        or tentativa != tentativa_id
    ):
        raise ValueError("Tentativa invalida.")

    if (
        not sessao
        or len(sessao) > 255
        or sessao != sessao_id
        or not sessao.startswith("cs_")
    ):
        raise ValueError("Sessao Stripe invalida.")

    if (
        not isinstance(agora_utc, datetime)
        or agora_utc.tzinfo is None
        or agora_utc.utcoffset() is None
    ):
        raise ValueError("Data UTC invalida.")

    agora = agora_utc.astimezone(
        timezone.utc
    ).replace(tzinfo=None)

    return (
        update(tabela)
        .where(
            tabela.c.barbearia_id == barbearia_id,
            tabela.c.tentativa_id == tentativa,
            tabela.c.estado == "reservado",
            tabela.c.stripe_checkout_session_id.is_(None),
        )
        .values(
            stripe_checkout_session_id=sessao,
            estado="sessao_criada",
            atualizado_em=agora,
        )
        .returning(tabela.c.tentativa_id)
    )

# BITSAGENDA_STRIPE_RESERVA_CAS_EXECUCAO_V1
def executar_registro_sessao_reserva(
    *,
    db,
    tabela,
    barbearia_id,
    tentativa_id,
    sessao_id,
    agora_utc,
):
    """
    Registra a sessao apenas se a tentativa ainda estiver vigente.

    O resultado sessao_registrada exige RETURNING correto
    e commit concluido sem excecao.

    Em caso de falha, o chamador nao deve criar
    outra sessao Stripe automaticamente.
    """
    instrucao = montar_update_sessao_reserva_checkout(
        tabela=tabela,
        barbearia_id=barbearia_id,
        tentativa_id=tentativa_id,
        sessao_id=sessao_id,
        agora_utc=agora_utc,
    )

    try:
        resultado = db.execute(instrucao)
        tentativa_atualizada = resultado.scalar_one_or_none()

        if tentativa_atualizada is None:
            db.rollback()
            return "reserva_nao_atualizada"

        if tentativa_atualizada != tentativa_id:
            db.rollback()
            return "resultado_invalido"

        db.commit()
        return "sessao_registrada"

    except SQLAlchemyError:
        try:
            db.rollback()
        except SQLAlchemyError:
            pass

        return "erro_persistencia"

# BITSAGENDA_STRIPE_CAS_SESSAO_ISOLADA_V1
def executar_registro_sessao_reserva_isolado(
    *,
    abrir_sessao,
    db_comercial,
    tabela,
    barbearia_id,
    tentativa_id,
    sessao_id,
    agora_utc,
):
    """
    Registra a sessao Stripe em transacao separada.

    Um resultado diferente de sessao_registrada
    nao confirma a persistencia local.

    Em falhas, a operacao exige verificacao do
    estado persistido antes de qualquer repeticao.
    """
    if not callable(abrir_sessao) or db_comercial is None:
        return "erro_isolamento"

    sessao = None
    resultado = "erro_persistencia"

    try:
        sessao = abrir_sessao()

        if sessao is None:
            return "erro_isolamento"

        if sessao is db_comercial:
            return "erro_isolamento"

        resultado = executar_registro_sessao_reserva(
            db=sessao,
            tabela=tabela,
            barbearia_id=barbearia_id,
            tentativa_id=tentativa_id,
            sessao_id=sessao_id,
            agora_utc=agora_utc,
        )

        if resultado not in (
            "sessao_registrada",
            "reserva_nao_atualizada",
            "resultado_invalido",
            "erro_persistencia",
        ):
            resultado = "erro_persistencia"

    except Exception:
        resultado = "erro_persistencia"

        if sessao is not None and sessao is not db_comercial:
            try:
                sessao.rollback()
            except Exception:
                pass

    if sessao is not None and sessao is not db_comercial:
        try:
            sessao.close()
        except Exception:
            return "erro_persistencia"

    return resultado
