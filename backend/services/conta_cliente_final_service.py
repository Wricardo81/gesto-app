"""Cadastro isolado de contas de clientes finais."""

import re
import unicodedata
from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError

from models import ContaClienteFinal
from security import gerar_hash_senha


def normalizar_email_cliente(email: str) -> str:
    return str(email or "").strip().lower()


def validar_dados_conta_cliente(
    *,
    nome: str,
    email: str,
    senha: str,
    telefone: str | None = None,
) -> dict:
    nome = str(nome or "").strip()
    email = normalizar_email_cliente(email)
    telefone = str(telefone or "").strip() or None

    if len(nome) < 2 or len(nome) > 160:
        raise ValueError("Nome invalido.")

    if (
        len(email) > 255
        or not re.fullmatch(
            r"[^\s@]+@[^\s@]+\.[^\s@]+",
            email,
        )
    ):
        raise ValueError("E-mail invalido.")

    if not isinstance(senha, str) or len(senha) < 12:
        raise ValueError(
            "A senha deve possuir pelo menos 12 caracteres."
        )

    if len(senha.encode("utf-8")) > 72:
        raise ValueError(
            "Senha excede o limite seguro do algoritmo atual."
        )

    if telefone is not None:
        digitos = re.sub(r"\D", "", telefone)

        if not 10 <= len(digitos) <= 13:
            raise ValueError("Telefone invalido.")

        telefone = digitos

    return {
        "nome": nome,
        "email": email,
        "senha": senha,
        "telefone": telefone,
    }


def criar_conta_cliente_final(
    *,
    db,
    nome: str,
    email: str,
    senha: str,
    telefone: str | None = None,
    confirmar_transacao: bool = True,
) -> ContaClienteFinal:
    dados = validar_dados_conta_cliente(
        nome=nome,
        email=email,
        senha=senha,
        telefone=telefone,
    )

    existente = (
        db.query(ContaClienteFinal)
        .filter(ContaClienteFinal.email == dados["email"])
        .first()
    )

    if existente:
        raise ValueError("Nao foi possivel concluir o cadastro.")

    agora = datetime.now(timezone.utc).replace(tzinfo=None)

    conta = ContaClienteFinal(
        nome=dados["nome"],
        email=dados["email"],
        telefone=dados["telefone"],
        senha_hash=gerar_hash_senha(dados["senha"]),
        email_confirmado_em=None,
        ativo=True,
        criado_em=agora,
        atualizado_em=agora,
    )

    db.add(conta)

    try:
        if confirmar_transacao:
            db.commit()
        else:
            db.flush()
        db.refresh(conta)
    except IntegrityError:
        db.rollback()
        raise ValueError(
            "Nao foi possivel concluir o cadastro."
        ) from None

    return conta
