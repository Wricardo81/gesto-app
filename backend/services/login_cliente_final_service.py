"""Autenticacao exclusiva da conta do cliente final."""

import re

from models import ContaClienteFinal
from security import (
    criar_token_acesso,
    decodificar_token,
    verificar_senha,
)
from services.conta_cliente_final_service import (
    normalizar_email_cliente,
)


class CredenciaisClienteInvalidas(ValueError):
    """Falha de autenticacao sem revelar a causa exata."""


def autenticar_cliente_final(*, db, email: str, senha: str) -> dict:
    email = normalizar_email_cliente(email)

    if (
        not email
        or len(email) > 255
        or not isinstance(senha, str)
        or not senha
    ):
        raise CredenciaisClienteInvalidas(
            "Credenciais invalidas."
        )

    conta = (
        db.query(ContaClienteFinal)
        .filter(ContaClienteFinal.email == email)
        .first()
    )

    if (
        conta is None
        or not conta.ativo
        or conta.email_confirmado_em is None
        or not verificar_senha(senha, conta.senha_hash)
    ):
        raise CredenciaisClienteInvalidas(
            "Credenciais invalidas."
        )

    token = criar_token_acesso(
        {
            "sub": str(conta.id),
            "tipo_conta": "cliente_final",
            "finalidade": "sessao_cliente_final",
            "sessao_versao": conta.sessao_versao,
        }
    )

    return {
        "access_token": token,
        "token_type": "bearer",
        "cliente_id": conta.id,
    }


def validar_sessao_cliente_final(*, db, token: str):
    if not isinstance(token, str) or not token:
        raise CredenciaisClienteInvalidas(
            "Sessao invalida."
        )

    payload = decodificar_token(token)

    if (
        payload.get("tipo_conta") != "cliente_final"
        or payload.get("finalidade") != "sessao_cliente_final"
        or payload.get("role") is not None
        or payload.get("tenant_slug") is not None
        or payload.get("usuario_operacional_id") is not None
    ):
        raise CredenciaisClienteInvalidas(
            "Sessao invalida."
        )

    identificador = payload.get("sub")

    if (
        not isinstance(identificador, str)
        or not re.fullmatch(r"[1-9][0-9]*", identificador)
    ):
        raise CredenciaisClienteInvalidas(
            "Sessao invalida."
        )

    conta = db.get(ContaClienteFinal, int(identificador))

    if (
        conta is None
        or not conta.ativo
        or conta.email_confirmado_em is None
    ):
        raise CredenciaisClienteInvalidas(
            "Sessao invalida."
        )

    versao_token = payload.get("sessao_versao")

    if (
        type(versao_token) is not int
        or versao_token != conta.sessao_versao
    ):
        raise CredenciaisClienteInvalidas(
            "Sessao invalida."
        )

    return conta
