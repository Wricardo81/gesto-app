"""
Construtor SQL da reserva de checkout Stripe.

BITSAGENDA_STRIPE_RESERVA_INSERT_ATOMICO_V1

Nao executa comandos SQL, nao chama Stripe e nao
modifica estados financeiros.

O resultado da insercao devera ser interpretado
posteriormente pelo servico transacional.
"""

from datetime import datetime, timezone

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import SQLAlchemyError


def montar_insert_reserva_checkout(
    *,
    tabela,
    barbearia_id,
    tentativa_id,
    payload_fingerprint,
    agora_utc,
    expira_em_utc,
):
    """
    Retorna um INSERT PostgreSQL nao executado.

    Se ja existir reserva para a empresa, nenhuma
    linha sera inserida nem retornada.

    Uma tentativa duplicada de outra empresa ainda
    podera gerar IntegrityError, a ser tratado na
    camada de persistencia.
    """
    if (
        getattr(tabela, "name", None)
        != "stripe_checkout_reservas"
    ):
        raise ValueError("Tabela de reserva invalida.")

    obrigatorias = {
        "barbearia_id",
        "tentativa_id",
        "payload_fingerprint",
        "estado",
        "criado_em",
        "atualizado_em",
        "expira_em",
    }

    if not obrigatorias.issubset(set(tabela.c.keys())):
        raise ValueError("Colunas da reserva incompletas.")

    if (
        not isinstance(barbearia_id, int)
        or isinstance(barbearia_id, bool)
        or barbearia_id <= 0
    ):
        raise ValueError("Identificador da empresa invalido.")

    tentativa = str(tentativa_id or "").strip()

    if (
        not tentativa
        or len(tentativa) > 64
        or tentativa != tentativa_id
    ):
        raise ValueError("Identificador de tentativa invalido.")

    # BITSAGENDA_STRIPE_RESERVA_INSERT_FINGERPRINT_V1
    if (
        not isinstance(payload_fingerprint, str)
        or len(payload_fingerprint) != 64
        or any(
            caractere not in "0123456789abcdef"
            for caractere in payload_fingerprint
        )
    ):
        raise ValueError("Fingerprint de checkout invalido.")

    if not isinstance(agora_utc, datetime):
        raise ValueError("Data atual invalida.")

    if not isinstance(expira_em_utc, datetime):
        raise ValueError("Data de expiracao invalida.")

    if (
        agora_utc.tzinfo is None
        or agora_utc.utcoffset() is None
        or expira_em_utc.tzinfo is None
        or expira_em_utc.utcoffset() is None
    ):
        raise ValueError("Datas devem incluir fuso horario.")

    agora = agora_utc.astimezone(
        timezone.utc
    ).replace(tzinfo=None)

    expiracao = expira_em_utc.astimezone(
        timezone.utc
    ).replace(tzinfo=None)

    if expiracao <= agora:
        raise ValueError("Expiracao precisa ser futura.")

    return (
        insert(tabela)
        .values(
            barbearia_id=barbearia_id,
            tentativa_id=tentativa,
            payload_fingerprint=payload_fingerprint,
            estado="reservado",
            criado_em=agora,
            atualizado_em=agora,
            expira_em=expiracao,
        )
        .on_conflict_do_nothing(
            index_elements=[tabela.c.barbearia_id]
        )
        .returning(tabela.c.tentativa_id)
    )

# BITSAGENDA_STRIPE_RESERVA_EXECUCAO_V1
def executar_reserva_checkout(
    *,
    db,
    tabela,
    barbearia_id,
    tentativa_id,
    payload_fingerprint,
    agora_utc,
    expira_em_utc,
):
    """
    Executa a tentativa de reserva e confirma a transacao.

    O resultado 'reserva_conquistada' so e retornado
    apos commit bem-sucedido.

    Nao chama Stripe nem modifica o plano da empresa.
    """
    instrucao = montar_insert_reserva_checkout(
        tabela=tabela,
        barbearia_id=barbearia_id,
        tentativa_id=tentativa_id,
        payload_fingerprint=payload_fingerprint,
        agora_utc=agora_utc,
        expira_em_utc=expira_em_utc,
    )

    try:
        resultado = db.execute(instrucao)
        vencedora = resultado.scalar_one_or_none()

        if vencedora is None:
            db.rollback()
            return "reserva_existente"

        if vencedora != tentativa_id:
            db.rollback()
            return "resultado_invalido"

        db.commit()
        return "reserva_conquistada"

    except SQLAlchemyError:
        db.rollback()
        return "erro_persistencia"

# BITSAGENDA_STRIPE_RESERVA_SESSAO_ISOLADA_V1
def executar_reserva_checkout_isolada(
    *,
    abrir_sessao,
    db_comercial,
    tabela,
    barbearia_id,
    tentativa_id,
    payload_fingerprint,
    agora_utc,
    expira_em_utc,
):
    """
    Executa a reserva usando sessao exclusiva.

    abrir_sessao deve ser uma fabrica, como SessaoLocal.

    Nao compartilha a transacao comercial e nunca
    autoriza criar uma sessao Stripe diretamente.

    Em falhas de commit, o resultado remoto/local pode
    ser indeterminado e exige conciliacao conservadora.
    """
    if not callable(abrir_sessao) or db_comercial is None:
        return "erro_isolamento"

    sessao = None
    resultado = "erro_persistencia"

    try:
        sessao = abrir_sessao()

        if sessao is None or sessao is db_comercial:
            return "erro_isolamento"

        resultado = executar_reserva_checkout(
            db=sessao,
            tabela=tabela,
            barbearia_id=barbearia_id,
            tentativa_id=tentativa_id,
            payload_fingerprint=payload_fingerprint,
            agora_utc=agora_utc,
            expira_em_utc=expira_em_utc,
        )

        if resultado not in (
            "reserva_conquistada",
            "reserva_existente",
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
