"""Consulta de uma reserva pertencente a conta autenticada."""

from fastapi import HTTPException

from models import Agendamento, VinculoContaAgendamento
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
    validar_sessao_cliente_final,
)
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)


class AgendamentoClienteNaoEncontrado(ValueError):
    """Reserva nao encontrada no escopo autorizado da conta."""


def obter_detalhe_agendamento_cliente_final(
    *,
    db,
    token_sessao: str,
    tenant_slug: str,
    agendamento_id: int,
):
    """Retorna apenas reserva vinculada a conta e estabelecimento."""

    if not isinstance(token_sessao, str) or not token_sessao.strip():
        raise SessaoVinculoInvalida("Sessao invalida.")

    try:
        conta = validar_sessao_cliente_final(
            db=db,
            token=token_sessao,
        )
    except (CredenciaisClienteInvalidas, ValueError):
        raise SessaoVinculoInvalida("Sessao invalida.") from None
    except HTTPException as erro:
        if erro.status_code != 401:
            raise
        raise SessaoVinculoInvalida("Sessao invalida.") from None

    if (
        not isinstance(tenant_slug, str)
        or not tenant_slug.strip()
        or type(agendamento_id) is not int
        or agendamento_id <= 0
    ):
        raise ValueError("Parametros de reserva invalidos.")

    reserva = (
        db.query(Agendamento)
        .join(
            VinculoContaAgendamento,
            VinculoContaAgendamento.agendamento_id == Agendamento.id,
        )
        .filter(
            Agendamento.id == agendamento_id,
            Agendamento.barbearia_slug == tenant_slug,
            VinculoContaAgendamento.conta_cliente_id == conta.id,
        )
        .one_or_none()
    )

    if reserva is None:
        # Mesma resposta para reserva inexistente ou de terceiro.
        raise AgendamentoClienteNaoEncontrado(
            "Agendamento nao encontrado."
        )

    return {
        "id": reserva.id,
        "codigo_publico": reserva.codigo_publico,
        "tenant_slug": reserva.barbearia_slug,
        "servico": reserva.servico,
        "profissional": reserva.profissional,
        "data": (
            reserva.data.isoformat()
            if reserva.data is not None
            else None
        ),
        "horario": reserva.horario,
        "status": reserva.status,
        "valor": reserva.valor,
    }
