"""Vinculo pendente entre conta global e estabelecimento.

Este servico:
- exige sessao valida do cliente;
- exige agendamento previamente comprovado pela mesma conta;
- limita a comprovacao ao estabelecimento solicitado;
- cria somente vinculo inativo;
- nao vincula outros agendamentos;
- nao permite ativacao administrativa ou automatica.
"""

from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError

from models import (
    Agendamento,
    Barbearia,
    VinculoContaAgendamento,
    VinculoContaEstabelecimento,
)
from services.login_cliente_final_service import (
    validar_sessao_cliente_final,
)


class VinculoEstabelecimentoNaoAutorizado(Exception):
    """Solicitacao sem comprovacao suficiente."""


def criar_vinculo_pendente_por_agendamento(
    *,
    db,
    token_sessao: str,
    tenant_slug: str,
    agendamento_id: int,
) -> dict:
    """Registra um vinculo inativo com base em reserva ja comprovada."""

    if (
        not isinstance(tenant_slug, str)
        or not tenant_slug.strip()
        or type(agendamento_id) is not int
        or agendamento_id <= 0
    ):
        raise VinculoEstabelecimentoNaoAutorizado(
            "Vinculo nao autorizado."
        )

    # A sessao global identifica a conta real.
    # Nunca aceitar conta_cliente_id informado pelo navegador.
    conta = validar_sessao_cliente_final(
        db=db,
        token=token_sessao,
    )

    # O tenant deve existir e corresponder exatamente ao slug.
    estabelecimento = (
        db.query(Barbearia)
        .filter(Barbearia.slug == tenant_slug)
        .one_or_none()
    )

    if estabelecimento is None:
        raise VinculoEstabelecimentoNaoAutorizado(
            "Vinculo nao autorizado."
        )

    # Somente um agendamento previamente comprovado e vinculado
    # a esta conta pode fundamentar o relacionamento.
    comprovacao = (
        db.query(VinculoContaAgendamento.id)
        .join(
            Agendamento,
            Agendamento.id
            == VinculoContaAgendamento.agendamento_id,
        )
        .filter(
            VinculoContaAgendamento.conta_cliente_id == conta.id,
            Agendamento.id == agendamento_id,
            Agendamento.barbearia_slug == tenant_slug,
        )
        .first()
    )

    if comprovacao is None:
        raise VinculoEstabelecimentoNaoAutorizado(
            "Vinculo nao autorizado."
        )

    existente = (
        db.query(VinculoContaEstabelecimento)
        .filter(
            VinculoContaEstabelecimento.conta_cliente_id
            == conta.id,
            VinculoContaEstabelecimento.barbearia_id
            == estabelecimento.id,
        )
        .one_or_none()
    )

    if existente is not None:
        # Nao reativar vinculos previamente desativados.
        # A existencia do vinculo nao concede acesso a reservas.
        return {
            "vinculo_id": existente.id,
            "ativo": bool(existente.ativo),
            "criado": False,
        }

    vinculo = VinculoContaEstabelecimento(
        conta_cliente_id=conta.id,
        barbearia_id=estabelecimento.id,
        ativo=False,
        origem_comprovacao="agendamento_comprovado",
        criado_em=datetime.now(timezone.utc).replace(
            tzinfo=None
        ),
        ativado_em=None,
    )

    try:
        db.add(vinculo)
        db.commit()
        db.refresh(vinculo)
    except IntegrityError:
        db.rollback()
        raise VinculoEstabelecimentoNaoAutorizado(
            "Vinculo nao autorizado."
        ) from None
    except Exception:
        db.rollback()
        raise

    return {
        "vinculo_id": vinculo.id,
        "ativo": False,
        "criado": True,
    }
