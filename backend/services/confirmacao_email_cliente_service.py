"""Confirmacao de e-mail das contas de clientes finais."""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)

VALIDADE_TOKEN_MINUTOS = 30


def agora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def calcular_hash_token_confirmacao(token: str) -> str:
    if not isinstance(token, str):
        raise ValueError("Token invalido.")

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def emitir_token_confirmacao_email(*, db, conta_id: int, invalidar_anteriores: bool = True, confirmar_transacao: bool = True):
    """Emite token para conta existente ainda nao confirmada."""

    conta = (
        db.query(ContaClienteFinal)
        .filter(ContaClienteFinal.id == conta_id)
        .first()
    )

    if conta is None or not conta.ativo:
        raise ValueError("Conta indisponivel.")

    if conta.email_confirmado_em is not None:
        raise ValueError("E-mail ja confirmado.")

    momento = agora_utc()

    anteriores = (
        db.query(TokenConfirmacaoEmailCliente)
        .filter(
            TokenConfirmacaoEmailCliente.conta_cliente_id
            == conta.id,
            TokenConfirmacaoEmailCliente.utilizado_em.is_(None),
        )
        .all()
    )

    if invalidar_anteriores:
        for anterior in anteriores:
            anterior.utilizado_em = momento

    token = secrets.token_urlsafe(32)

    registro = TokenConfirmacaoEmailCliente(
        conta_cliente_id=conta.id,
        token_hash=calcular_hash_token_confirmacao(token),
        criado_em=momento,
        expira_em=momento + timedelta(
            minutes=VALIDADE_TOKEN_MINUTOS
        ),
        utilizado_em=None,
    )

    db.add(registro)
    if confirmar_transacao:
        db.commit()
    else:
        db.flush()

    return token


def confirmar_email_cliente(*, db, token: str) -> bool:
    """Consome token uma unica vez por atualizacao condicional."""

    if not isinstance(token, str) or not token:
        return False

    if len(token) > 256:
        return False

    hash_recebido = calcular_hash_token_confirmacao(token)
    momento = agora_utc()

    # Uma unica operacao UPDATE decide qual requisicao
    # consegue consumir um token ainda valido.
    atualizados = (
        db.query(TokenConfirmacaoEmailCliente)
        .filter(
            TokenConfirmacaoEmailCliente.token_hash
            == hash_recebido,
            TokenConfirmacaoEmailCliente.utilizado_em.is_(None),
            TokenConfirmacaoEmailCliente.expira_em > momento,
        )
        .update(
            {
                TokenConfirmacaoEmailCliente.utilizado_em:
                momento,
            },
            synchronize_session=False,
        )
    )

    if atualizados != 1:
        db.rollback()
        return False

    registro = (
        db.query(TokenConfirmacaoEmailCliente)
        .filter(
            TokenConfirmacaoEmailCliente.token_hash
            == hash_recebido
        )
        .first()
    )

    conta = (
        db.query(ContaClienteFinal)
        .filter(
            ContaClienteFinal.id
            == registro.conta_cliente_id,
            ContaClienteFinal.ativo.is_(True),
            ContaClienteFinal.email_confirmado_em.is_(None),
        )
        .first()
    )

    if conta is None:
        db.rollback()
        return False

    conta.email_confirmado_em = momento
    conta.atualizado_em = momento

    db.commit()
    return True
