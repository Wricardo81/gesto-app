"""Cancelamento de reserva por conta autenticada e vinculada."""

from datetime import datetime, timezone

from fastapi import HTTPException

from models import Agendamento, VinculoContaAgendamento
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
    validar_sessao_cliente_final,
)
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)


class CancelamentoClienteNaoEncontrado(ValueError):
    """Reserva inexistente ou fora do escopo da conta."""


class CancelamentoClienteNaoPermitido(ValueError):
    """Regra de negocio impede cancelar esta reserva."""


def cancelar_agendamento_conta_cliente_final(
    *,
    db,
    token_sessao: str,
    tenant_slug: str,
    agendamento_id: int,
    motivo_cancelamento: str | None = None,
):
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
        raise ValueError("Parametros invalidos.")

    if motivo_cancelamento is not None:
        if not isinstance(motivo_cancelamento, str):
            raise ValueError("Motivo invalido.")
        if len(motivo_cancelamento) > 500:
            raise ValueError("Motivo muito longo.")

    # Bloqueio da reserva: no PostgreSQL, trava apenas a linha
    # de Agendamento, nao a tabela de vinculos.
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
        .with_for_update(of=Agendamento)
        .one_or_none()
    )

    if reserva is None:
        raise CancelamentoClienteNaoEncontrado(
            "Agendamento nao encontrado."
        )

    # Reutilizar a politica existente; nao chamar a rota OTP.
    from routers.agendamento_router import (
        obter_configuracao_cancelamento,
        calcular_permissao_cancelamento_cliente,
    )

    limite_horas = obter_configuracao_cancelamento(db, tenant_slug)
    permissao = calcular_permissao_cancelamento_cliente(
        reserva,
        limite_horas,
    )

    if not permissao["pode_cancelar"]:
        raise CancelamentoClienteNaoPermitido(
            permissao["motivo"]
        )

    motivo = (
        motivo_cancelamento.strip()
        if motivo_cancelamento and motivo_cancelamento.strip()
        else "Cancelado pelo cliente"
    )

    reserva.status = "cancelado"
    reserva.motivo_cancelamento = motivo
    reserva.cancelado_por = "cliente"
    reserva.cancelado_em = datetime.now(timezone.utc).replace(
        tzinfo=None
    )

    from services import (
        push_notification_service,
        push_outbox_service,
    )

    try:
        payload = (
            push_notification_service
            .montar_payload_cancelamento_agendamento_admin(
                reserva
            )
        )

        push_outbox_service.criar_ou_obter_evento_outbox(
            db,
            barbearia_slug=tenant_slug,
            chave_idempotencia=(
                f"cancelamento-agendamento:{reserva.id}"
            ),
            evento="cancelamento_agendamento",
            agendamento_id=reserva.id,
            payload=payload,
            commit=False,
        )

        db.commit()
        db.refresh(reserva)

    except Exception:
        db.rollback()
        raise

    return {
        "mensagem": "Agendamento cancelado com sucesso.",
        "agendamento_id": reserva.id,
        "status": reserva.status,
    }
