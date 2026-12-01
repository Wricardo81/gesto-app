"""Reagendamento de reserva vinculada a conta autenticada."""

from datetime import datetime, timezone

from fastapi import HTTPException

from models import (
    Agendamento,
    Barbearia,
    VinculoContaAgendamento,
)
from services import (
    agendamento_service,
    push_notification_service,
    push_outbox_service,
)
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
    validar_sessao_cliente_final,
)
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)


class ReagendamentoClienteNaoEncontrado(ValueError):
    """Reserva inexistente ou fora do escopo da conta."""


class ReagendamentoClienteNaoPermitido(ValueError):
    """Prazo ou status nao permite reagendar."""


def validar_estabelecimento_para_reagendamento(db, tenant_slug):
    """Reutiliza a verificacao operacional da rota existente."""
    from routers.agendamento_router import validar_empresa_pode_operar

    empresa = (
        db.query(Barbearia)
        .filter(Barbearia.slug == tenant_slug)
        .first()
    )

    if empresa is None:
        raise ReagendamentoClienteNaoEncontrado(
            "Agendamento nao encontrado."
        )

    validar_empresa_pode_operar(db=db, empresa=empresa)


def reagendar_agendamento_conta_cliente_final(
    *,
    db,
    token_sessao: str,
    tenant_slug: str,
    agendamento_id: int,
    nova_data: str,
    novo_horario: str,
):
    """Reagenda somente reserva vinculada a conta autenticada."""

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

    if (
        not isinstance(tenant_slug, str)
        or not tenant_slug.strip()
        or type(agendamento_id) is not int
        or agendamento_id <= 0
        or not isinstance(nova_data, str)
        or not nova_data.strip()
        or not isinstance(novo_horario, str)
        or not novo_horario.strip()
    ):
        raise ValueError("Parametros invalidos.")

    # No PostgreSQL, a linha da reserva fica bloqueada
    # durante autorizacao, verificacoes e atualizacao.
    reserva = (
        db.query(Agendamento)
        .join(
            VinculoContaAgendamento,
            VinculoContaAgendamento.agendamento_id
            == Agendamento.id,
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
        raise ReagendamentoClienteNaoEncontrado(
            "Agendamento nao encontrado."
        )

    from routers.agendamento_router import (
        obter_configuracao_cancelamento,
        calcular_permissao_reagendamento_cliente,
    )

    try:
        validar_estabelecimento_para_reagendamento(
            db, tenant_slug
        )

        limite_horas = obter_configuracao_cancelamento(
            db, tenant_slug
        )

        permissao = calcular_permissao_reagendamento_cliente(
            reserva, limite_horas
        )

        if not permissao["pode_reagendar"]:
            raise ReagendamentoClienteNaoPermitido(
                permissao["motivo_reagendamento"]
            )

        data_anterior = reserva.data
        horario_anterior = str(reserva.horario or "")

        # Servico existente: valida formato, profissional,
        # aptidao, bloqueia agenda e verifica disponibilidade.
        reserva = agendamento_service.reagendar_agendamento_existente(
            db=db,
            tenant_slug=tenant_slug,
            agendamento=reserva,
            nova_data=nova_data,
            novo_horario=novo_horario,
            commit=False,
        )

        data_anterior_str = (
            data_anterior.isoformat()
            if hasattr(data_anterior, "isoformat")
            else str(data_anterior)
        )

        data_nova_str = (
            reserva.data.isoformat()
            if hasattr(reserva.data, "isoformat")
            else str(reserva.data)
        )
        horario_novo = str(reserva.horario or "")

        payload = (
            push_notification_service
            .montar_payload_reagendamento_agendamento_admin(
                agendamento=reserva,
                data_anterior=data_anterior,
                horario_anterior=horario_anterior,
            )
        )

        chave_idempotencia = (
            f"reagendamento:{reserva.id}:"
            f"{data_anterior_str}:{horario_anterior}:"
            f"{data_nova_str}:{horario_novo}"
        )

        push_outbox_service.criar_ou_obter_evento_outbox(
            db,
            barbearia_slug=tenant_slug,
            chave_idempotencia=chave_idempotencia,
            evento="reagendamento_agendamento",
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
        "mensagem": "Agendamento reagendado com sucesso.",
        "agendamento_id": reserva.id,
        "data": data_nova_str,
        "horario": horario_novo,
        "status": reserva.status,
    }
