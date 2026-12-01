"""Vinculacao autenticada de reservas comprovadas."""

from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from models import Agendamento, VinculoContaAgendamento
from services.acesso_individual_cliente_service import (
    validar_credencial_acesso_individual,
)
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
    validar_sessao_cliente_final,
)


class VinculoNaoAutorizado(ValueError):
    """Acesso a reserva nao comprovado."""


class SessaoVinculoInvalida(VinculoNaoAutorizado):
    """Sessao ausente, invalida ou expirada."""


def vincular_agendamento_a_conta(
    *,
    db,
    token_sessao: str,
    tenant_slug: str,
    codigo_publico: str,
    credencial_individual: str,
    chave_secreta: str,
):
    try:
        conta = validar_sessao_cliente_final(
            db=db,
            token=token_sessao,
        )
    except (CredenciaisClienteInvalidas, ValueError):
        raise SessaoVinculoInvalida(
            "Vinculacao nao autorizada."
        ) from None
    except HTTPException as erro:
        if erro.status_code != 401:
            raise
        raise SessaoVinculoInvalida(
            "Vinculacao nao autorizada."
        ) from None

    if (
        not isinstance(tenant_slug, str)
        or not tenant_slug.strip()
        or not isinstance(codigo_publico, str)
        or not codigo_publico.strip()
    ):
        raise VinculoNaoAutorizado(
            "Vinculacao nao autorizada."
        )

    comprovado = validar_credencial_acesso_individual(
        credencial=credencial_individual,
        tenant_slug=tenant_slug,
        codigo_publico=codigo_publico,
        chave_secreta=chave_secreta,
    )

    if not comprovado:
        raise VinculoNaoAutorizado(
            "Vinculacao nao autorizada."
        )

    reserva = (
        db.query(Agendamento)
        .filter(
            Agendamento.barbearia_slug == tenant_slug,
            Agendamento.codigo_publico == codigo_publico,
        )
        .one_or_none()
    )

    if reserva is None:
        raise VinculoNaoAutorizado(
            "Vinculacao nao autorizada."
        )

    existente = (
        db.query(VinculoContaAgendamento)
        .filter(
            VinculoContaAgendamento.agendamento_id == reserva.id
        )
        .first()
    )

    if existente is not None:
        raise VinculoNaoAutorizado(
            "Vinculacao nao autorizada."
        )

    vinculo = VinculoContaAgendamento(
        conta_cliente_id=conta.id,
        agendamento_id=reserva.id,
        origem_comprovacao="credencial_individual",
        vinculado_em=datetime.now(timezone.utc).replace(
            tzinfo=None
        ),
    )

    try:
        db.add(vinculo)
        db.commit()
        db.refresh(vinculo)
    except IntegrityError:
        db.rollback()
        raise VinculoNaoAutorizado(
            "Vinculacao nao autorizada."
        ) from None
    except Exception:
        db.rollback()
        raise

    return {
        "agendamento_id": vinculo.agendamento_id,
        "vinculado": True,
    }
