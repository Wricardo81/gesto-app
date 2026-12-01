from datetime import timedelta
"""Reenvio seguro de confirmacao de e-mail."""

from models import (
    ContaClienteFinal,
    TokenConfirmacaoEmailCliente,
)
from services.conta_cliente_final_service import (
    normalizar_email_cliente,
)
from services.confirmacao_email_cliente_service import (
    emitir_token_confirmacao_email,
    calcular_hash_token_confirmacao,
    agora_utc,
)
from services.envio_confirmacao_cliente_service import (
    enviar_email_confirmacao_cliente,
)
from services.email_confirmacao_cliente_service import (
    montar_url_confirmacao_cliente,
)
from services.recuperacao_senha_email_service import (
    ErroTransporteEmail,
)


RESPOSTA_GENERICA = {
    "mensagem": (
        "Se o cadastro estiver aguardando confirmacao, "
        "enviaremos um novo e-mail."
    )
}


def solicitar_reenvio_confirmacao_cliente(
    *,
    db,
    email: str,
    base_url_confirmacao: str,
) -> dict:
    email_normalizado = normalizar_email_cliente(email)

    if not email_normalizado or len(email_normalizado) > 255:
        return RESPOSTA_GENERICA.copy()

    conta = (
        db.query(ContaClienteFinal)
        .filter(
            ContaClienteFinal.email == email_normalizado,
            ContaClienteFinal.ativo.is_(True),
            ContaClienteFinal.email_confirmado_em.is_(None),
        )
        .first()
    )

    if conta is None:
        return RESPOSTA_GENERICA.copy()

    # Valida configuracao da URL antes de emitir o token.
    montar_url_confirmacao_cliente(
        base_url=base_url_confirmacao,
        token="validacao",
    )

    # Limite persistido por conta.
    momento_limite = agora_utc()

    recentes = (
        db.query(TokenConfirmacaoEmailCliente)
        .filter(
            TokenConfirmacaoEmailCliente.conta_cliente_id
            == conta.id,
            TokenConfirmacaoEmailCliente.criado_em
            > momento_limite - timedelta(hours=1),
        )
        .order_by(
            TokenConfirmacaoEmailCliente.criado_em.desc()
        )
        .all()
    )

    if len(recentes) >= 5:
        return RESPOSTA_GENERICA.copy()

    if (
        recentes
        and recentes[0].criado_em
        > momento_limite - timedelta(seconds=60)
    ):
        return RESPOSTA_GENERICA.copy()

    # O token antigo permanece valido durante a tentativa.
    token = emitir_token_confirmacao_email(
        db=db,
        conta_id=conta.id,
        invalidar_anteriores=False,
    )

    novo_hash = calcular_hash_token_confirmacao(token)
    momento = agora_utc()

    try:
        envio = enviar_email_confirmacao_cliente(
            email_destino=conta.email,
            nome_cliente=conta.nome,
            token=token,
            base_url=base_url_confirmacao,
        )

        aceito = envio.get("accepted") is True

    except ErroTransporteEmail:
        aceito = False

    if aceito:
        # Revoga os anteriores somente apos aceite do envio.
        (
            db.query(TokenConfirmacaoEmailCliente)
            .filter(
                TokenConfirmacaoEmailCliente.conta_cliente_id
                == conta.id,
                TokenConfirmacaoEmailCliente.token_hash
                != novo_hash,
                TokenConfirmacaoEmailCliente.utilizado_em.is_(None),
            )
            .update(
                {
                    TokenConfirmacaoEmailCliente.utilizado_em:
                    momento,
                },
                synchronize_session=False,
            )
        )
    else:
        # Invalida exclusivamente o novo token nao entregue.
        (
            db.query(TokenConfirmacaoEmailCliente)
            .filter(
                TokenConfirmacaoEmailCliente.conta_cliente_id
                == conta.id,
                TokenConfirmacaoEmailCliente.token_hash
                == novo_hash,
                TokenConfirmacaoEmailCliente.utilizado_em.is_(None),
            )
            .update(
                {
                    TokenConfirmacaoEmailCliente.utilizado_em:
                    momento,
                },
                synchronize_session=False,
            )
        )

    db.commit()
    return RESPOSTA_GENERICA.copy()
