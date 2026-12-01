"""Politica de limitacao do login do cliente final.

Nao realiza consultas nem escritas no banco.
"""

import hashlib
import hmac
from datetime import datetime, timedelta

MAX_TENTATIVAS = 5
JANELA_MINUTOS = 15
BLOQUEIO_MINUTOS = 15


def gerar_chave_limite_conta(
    *,
    email: str,
    chave_secreta: str,
) -> str:
    """Identificador nao reversivel, separado por finalidade."""

    if not isinstance(email, str) or not email.strip():
        raise ValueError("Identificador invalido.")

    if not isinstance(chave_secreta, str) or not chave_secreta:
        raise ValueError("Chave de protecao ausente.")

    email_normalizado = email.strip().lower()

    mensagem = (
        "bitsagenda:limite-login-cliente:v1:"
        + email_normalizado
    ).encode("utf-8")

    return hmac.new(
        chave_secreta.encode("utf-8"),
        mensagem,
        hashlib.sha256,
    ).hexdigest()


def avaliar_limite_login(
    *,
    tentativas: int,
    janela_inicio: datetime,
    bloqueado_ate: datetime | None,
    agora: datetime,
) -> dict:
    """Calcula a politica usando estado e horario recebidos."""

    if not isinstance(tentativas, int) or tentativas < 0:
        raise ValueError("Contador invalido.")

    if bloqueado_ate is not None and agora < bloqueado_ate:
        return {
            "permitido": False,
            "reiniciar_janela": False,
            "bloqueado_ate": bloqueado_ate,
        }

    janela_expirada = (
        agora >= janela_inicio + timedelta(
            minutes=JANELA_MINUTOS
        )
    )

    if janela_expirada:
        return {
            "permitido": True,
            "reiniciar_janela": True,
            "bloqueado_ate": None,
        }

    if tentativas >= MAX_TENTATIVAS:
        return {
            "permitido": False,
            "reiniciar_janela": False,
            "bloqueado_ate": agora + timedelta(
                minutes=BLOQUEIO_MINUTOS
            ),
        }

    return {
        "permitido": True,
        "reiniciar_janela": False,
        "bloqueado_ate": None,
    }
