"""Solicitacao segura de recuperacao do cliente final."""

from datetime import datetime, timedelta, timezone

from models import (
    ContaClienteFinal,
    TokenRecuperacaoSenhaClienteFinal,
)
from services.conta_cliente_final_service import (
    normalizar_email_cliente,
)
from services.recuperacao_senha_cliente_final_service import (
    emitir_token_recuperacao_cliente,
    hash_token_recuperacao,
)
from services.email_recuperacao_cliente_final_service import (
    ErroTransporteEmail,
    enviar_email_recuperacao_cliente,
)


INTERVALO_SEGUNDOS = 60
MAX_EMISSOES_HORA = 5

RESPOSTA_GENERICA = {
    "mensagem": (
        "Se existir uma conta elegivel, "
        "enviaremos instrucoes de recuperacao por e-mail."
    )
}


def agora_utc():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _revogar_token(db, token, momento):
    resumo = hash_token_recuperacao(token)

    try:
        (
            db.query(TokenRecuperacaoSenhaClienteFinal)
            .filter(
                TokenRecuperacaoSenhaClienteFinal.token_hash
                == resumo,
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
    except Exception:
        db.rollback()
        raise


def _revogar_tokens_anteriores(db, conta_id, token, momento):
    resumo = hash_token_recuperacao(token)

    try:
        (
            db.query(TokenRecuperacaoSenhaClienteFinal)
            .filter(
                TokenRecuperacaoSenhaClienteFinal.conta_cliente_id
                == conta_id,
                TokenRecuperacaoSenhaClienteFinal.token_hash
                != resumo,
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
    except Exception:
        db.rollback()
        raise


def solicitar_recuperacao_senha_cliente(
    *,
    db,
    email,
    base_url_recuperacao,
):
    email_normalizado = normalizar_email_cliente(email)

    conta = (
        db.query(ContaClienteFinal)
        .filter(
            ContaClienteFinal.email == email_normalizado,
            ContaClienteFinal.ativo.is_(True),
            ContaClienteFinal.email_confirmado_em.is_not(None),
        )
        .first()
    )

    if conta is None:
        return RESPOSTA_GENERICA.copy()

    momento = agora_utc()

    ultima_emissao = (
        db.query(TokenRecuperacaoSenhaClienteFinal)
        .filter(
            TokenRecuperacaoSenhaClienteFinal.conta_cliente_id
            == conta.id
        )
        .order_by(
            TokenRecuperacaoSenhaClienteFinal.criado_em.desc()
        )
        .first()
    )

    if ultima_emissao is not None:
        decorrido = (
            momento - ultima_emissao.criado_em
        ).total_seconds()

        if decorrido < INTERVALO_SEGUNDOS:
            return RESPOSTA_GENERICA.copy()

    inicio_hora = momento - timedelta(hours=1)

    quantidade = (
        db.query(TokenRecuperacaoSenhaClienteFinal)
        .filter(
            TokenRecuperacaoSenhaClienteFinal.conta_cliente_id
            == conta.id,
            TokenRecuperacaoSenhaClienteFinal.criado_em
            > inicio_hora,
        )
        .count()
    )

    if quantidade >= MAX_EMISSOES_HORA:
        return RESPOSTA_GENERICA.copy()

    token = emitir_token_recuperacao_cliente(
        db=db,
        conta_id=conta.id,
        revogar_anteriores=False,
    )

    try:
        resultado_envio = enviar_email_recuperacao_cliente(
            email_destino=conta.email,
            nome_cliente=conta.nome,
            token=token,
            base_url=base_url_recuperacao,
        )

        if not resultado_envio.get("accepted", False):
            raise ErroTransporteEmail(
                "Envio nao aceito pelo transporte."
            )

    except ErroTransporteEmail:
        _revogar_token(db, token, agora_utc())
        return RESPOSTA_GENERICA.copy()

    except Exception:
        _revogar_token(db, token, agora_utc())
        raise

    _revogar_tokens_anteriores(
        db,
        conta.id,
        token,
        agora_utc(),
    )

    return RESPOSTA_GENERICA.copy()
