"""Consulta de reservas vinculadas a conta do cliente final."""

from fastapi import HTTPException

from models import Agendamento, VinculoContaAgendamento
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
    validar_sessao_cliente_final,
)
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)


def listar_agendamentos_cliente_final(
    *,
    db,
    token_sessao: str,
    tenant_slug: str | None = None,
    limite: int = 20,
    deslocamento: int = 0,
):
    """Retorna pagina de reservas da conta autenticada."""

    if not isinstance(token_sessao, str) or not token_sessao.strip():
        raise SessaoVinculoInvalida("Sessao invalida.")

    try:
        conta = validar_sessao_cliente_final(
            db=db,
            token=token_sessao,
        )
    except (CredenciaisClienteInvalidas, ValueError):
        raise SessaoVinculoInvalida(
            "Sessao invalida."
        ) from None
    except HTTPException as erro:
        if erro.status_code != 401:
            raise
        raise SessaoVinculoInvalida(
            "Sessao invalida."
        ) from None

    if tenant_slug is not None:
        if (
            not isinstance(tenant_slug, str)
            or not tenant_slug.strip()
        ):
            raise ValueError("Estabelecimento invalido.")

    if (
        type(limite) is not int
        or not 1 <= limite <= 100
        or type(deslocamento) is not int
        or not 0 <= deslocamento <= 10000
    ):
        raise ValueError("Paginacao invalida.")

    consulta = (
        db.query(Agendamento)
        .join(
            VinculoContaAgendamento,
            VinculoContaAgendamento.agendamento_id
            == Agendamento.id,
        )
        .filter(
            VinculoContaAgendamento.conta_cliente_id
            == conta.id
        )
    )

    if tenant_slug is not None:
        consulta = consulta.filter(
            Agendamento.barbearia_slug == tenant_slug
        )

    reservas = consulta.order_by(
        Agendamento.data.desc(),
        Agendamento.horario.desc(),
        Agendamento.id.desc(),
    ).limit(limite).offset(deslocamento).all()

    # Lista de campos permitidos.
    # Nao incluir dados administrativos ou dados de outros clientes.
    return [
        {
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
        for reserva in reservas
    ]
