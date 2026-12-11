
"""Regressao: nunca enviar OTP antes de confirmar a reserva."""

from unittest.mock import patch

from sqlalchemy import event
from sqlalchemy.orm import Session

from models import DesafioVerificacaoCliente
from test_http_solicitacao_otp_cliente import (
    ambiente_solicitacao,
    solicitar,
)


def test_commit_falha_antes_de_qualquer_envio(
    ambiente_solicitacao,
):
    client, engine = ambiente_solicitacao

    mensagens = []

    def simular_envio(**kwargs):
        mensagens.append("mensagem_aceita")
        return {
            "enviado": True,
            "provider": "meta",
            "provider_message_id": "mensagem-ficticia",
        }

    def bloquear_commit(connection):
        raise RuntimeError("Falha simulada no commit")

    # O evento intercepta o commit no banco SQLite de teste.
    # Nao altera o banco operacional.
    with patch(
        "services.cliente_otp_delivery_service.enviar_otp_meta",
        side_effect=simular_envio,
    ):
        event.listen(engine, "commit", bloquear_commit)

        try:
            resposta = solicitar(client)
        finally:
            event.remove(engine, "commit", bloquear_commit)

    assert resposta.status_code in (500, 502, 503)

    # Regra de seguranca:
    # sem persistencia confirmada, nenhuma mensagem deve ser enviada.
    assert mensagens == []

    with Session(engine) as db:
        assert db.query(DesafioVerificacaoCliente).count() == 0
