"""Orquestracao do cadastro e confirmacao do cliente final."""

from services.conta_cliente_final_service import (
    criar_conta_cliente_final,
)
from services.confirmacao_email_cliente_service import (
    emitir_token_confirmacao_email,
)
from services.envio_confirmacao_cliente_service import (
    enviar_email_confirmacao_cliente,
)
from services.recuperacao_senha_email_service import (
    ErroTransporteEmail,
)


class ErroEnvioConfirmacaoCliente(Exception):
    """Cadastro preservado, mas confirmacao nao enviada."""


def cadastrar_cliente_e_solicitar_confirmacao(
    *,
    db,
    nome: str,
    email: str,
    senha: str,
    base_url_confirmacao: str,
    telefone: str | None = None,
) -> dict:
    """
    Cadastra cliente e solicita confirmacao por e-mail.

    Nunca retorna token ou hash de senha.
    A conta permanece nao confirmada em caso de
    falha de transporte, para permitir reenvio.
    """

    conta = criar_conta_cliente_final(
        db=db,
        nome=nome,
        email=email,
        senha=senha,
        telefone=telefone,
    )

    # A criacao da conta e persistida pelo servico
    # de cadastro. Falhas seguintes nao autenticam
    # nem removem automaticamente o cliente.

    try:
        token = emitir_token_confirmacao_email(
            db=db,
            conta_id=conta.id,
        )

        envio = enviar_email_confirmacao_cliente(
            email_destino=conta.email,
            nome_cliente=conta.nome,
            token=token,
            base_url=base_url_confirmacao,
        )

    except ErroTransporteEmail:
        db.rollback()
        raise ErroEnvioConfirmacaoCliente(
            "Cadastro criado, mas a confirmacao "
            "nao foi enviada. Solicite um novo envio."
        ) from None

    if envio.get("accepted") is not True:
        raise ErroEnvioConfirmacaoCliente(
            "Cadastro criado, mas o envio "
            "nao foi confirmado."
        )

    return {
        "conta_id": conta.id,
        "email": conta.email,
        "email_confirmado": False,
        "confirmacao_solicitada": True,
    }
