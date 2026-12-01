"""Tokens de recuperacao da conta do cliente final."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from models import (
    ContaClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)
from security import gerar_hash_senha


VALIDADE_MINUTOS = 30


def agora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def hash_token_recuperacao(token):
    if not isinstance(token, str) or not token:
        raise ValueError("Token invalido.")

    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def validar_nova_senha(senha):
    if (
        not isinstance(senha, str)
        or len(senha) < 12
        or len(senha.encode("utf-8")) > 72
    ):
        raise ValueError("Nova senha invalida.")


def emitir_token_recuperacao_cliente(*, db, conta_id, revogar_anteriores=True):
    conta = db.get(ContaClienteFinal, conta_id)

    if (
        conta is None
        or not conta.ativo
        or conta.email_confirmado_em is None
    ):
        raise ValueError("Conta indisponivel.")

    momento = agora_utc()
    token = secrets.token_urlsafe(32)

    try:
        if revogar_anteriores:
            # Revoga tokens anteriores da mesma conta.
            (
                db.query(TokenRecuperacaoSenhaClienteFinal)
                .filter(
                    TokenRecuperacaoSenhaClienteFinal.conta_cliente_id
                    == conta.id,
                    TokenRecuperacaoSenhaClienteFinal.utilizado_em.is_(None),
                    TokenRecuperacaoSenhaClienteFinal.revogado_em.is_(None),
                )
                .update(
                    {
                        TokenRecuperacaoSenhaClienteFinal.revogado_em:
                        momento
                    },
                    synchronize_session=False,
                )
            )

        db.add(
            TokenRecuperacaoSenhaClienteFinal(
                conta_cliente_id=conta.id,
                token_hash=hash_token_recuperacao(token),
                criado_em=momento,
                expira_em=momento + timedelta(
                    minutes=VALIDADE_MINUTOS
                ),
                utilizado_em=None,
                revogado_em=None,
            )
        )

        db.commit()
    except Exception:
        db.rollback()
        raise

    # Nunca registrar nem devolver este valor em uma API publica.
    # O token deve ser entregue somente por canal verificado.
    return token


def redefinir_senha_cliente(
    *,
    db,
    token,
    nova_senha,
):
    validar_nova_senha(nova_senha)

    if (
        not isinstance(token, str)
        or not token
        or len(token) > 256
    ):
        return False

    momento = agora_utc()
    resumo = hash_token_recuperacao(token)

    try:
        # O UPDATE condicional impede dois consumos bem-sucedidos
        # do mesmo token, desde que o banco respeite a transacao.
        consumidos = (
            db.query(TokenRecuperacaoSenhaClienteFinal)
            .filter(
                TokenRecuperacaoSenhaClienteFinal.token_hash == resumo,
                TokenRecuperacaoSenhaClienteFinal.utilizado_em.is_(None),
                TokenRecuperacaoSenhaClienteFinal.revogado_em.is_(None),
                TokenRecuperacaoSenhaClienteFinal.expira_em > momento,
            )
            .update(
                {
                    TokenRecuperacaoSenhaClienteFinal.utilizado_em:
                    momento
                },
                synchronize_session=False,
            )
        )

        if consumidos != 1:
            db.rollback()
            return False

        registro = (
            db.query(TokenRecuperacaoSenhaClienteFinal)
            .filter(
                TokenRecuperacaoSenhaClienteFinal.token_hash == resumo
            )
            .one()
        )

        conta = (
            db.query(ContaClienteFinal)
            .filter(
                ContaClienteFinal.id == registro.conta_cliente_id,
                ContaClienteFinal.ativo.is_(True),
                ContaClienteFinal.email_confirmado_em.is_not(None),
            )
            .first()
        )

        if conta is None:
            db.rollback()
            return False

        conta.senha_hash = gerar_hash_senha(nova_senha)
        conta.sessao_versao += 1
        conta.atualizado_em = momento

        # Revoga outros links de recuperacao ainda pendentes.
        (
            db.query(TokenRecuperacaoSenhaClienteFinal)
            .filter(
                TokenRecuperacaoSenhaClienteFinal.conta_cliente_id
                == conta.id,
                TokenRecuperacaoSenhaClienteFinal.token_hash != resumo,
                TokenRecuperacaoSenhaClienteFinal.utilizado_em.is_(None),
                TokenRecuperacaoSenhaClienteFinal.revogado_em.is_(None),
            )
            .update(
                {
                    TokenRecuperacaoSenhaClienteFinal.revogado_em:
                    momento
                },
                synchronize_session=False,
            )
        )

        db.commit()
        return True

    except Exception:
        db.rollback()
        raise
