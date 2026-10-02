from sqlalchemy.orm import Session

import models


def calcular_valor_comissao(
    valor_atendimento: float,
    comissao_tipo: str,
    comissao_valor: float,
) -> float:
    tipo = str(comissao_tipo or "nenhuma").strip().lower()
    valor_regra = float(comissao_valor or 0)
    valor_atendimento = float(valor_atendimento or 0)

    if tipo == "percentual":
        return round(
            valor_atendimento * valor_regra / 100,
            2,
        )

    if tipo == "valor_fixo":
        return round(valor_regra, 2)

    return 0.0


def gerar_comissao_atendimento_se_necessario(
    db: Session,
    agendamento: models.Agendamento,
) -> models.ComissaoAtendimento:
    existente = (
        db.query(models.ComissaoAtendimento)
        .filter(
            models.ComissaoAtendimento.barbearia_slug
            == agendamento.barbearia_slug,
            models.ComissaoAtendimento.agendamento_id
            == agendamento.id,
        )
        .first()
    )

    if existente:
        return existente

    profissional = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.barbearia_slug
            == agendamento.barbearia_slug,
            models.Profissional.nome
            == agendamento.profissional,
        )
        .first()
    )

    tipo = (
        profissional.comissao_tipo
        if profissional
        else "nenhuma"
    )

    valor_regra = float(
        profissional.comissao_valor or 0
        if profissional
        else 0
    )

    valor_atendimento = float(
        agendamento.valor or 0
    )

    valor_comissao = calcular_valor_comissao(
        valor_atendimento,
        tipo,
        valor_regra,
    )

    comissao = models.ComissaoAtendimento(
        barbearia_slug=agendamento.barbearia_slug,
        agendamento_id=agendamento.id,
        profissional_nome=agendamento.profissional,
        servico=agendamento.servico,
        valor_atendimento=valor_atendimento,
        comissao_tipo=tipo,
        comissao_regra_valor=valor_regra,
        valor_comissao=valor_comissao,
        status="pendente",
    )

    db.add(comissao)

    return comissao


def listar_comissoes_pendentes(
    db: Session,
    tenant_slug: str,
    profissional_nome: str | None = None,
) -> dict:
    consulta = (
        db.query(models.ComissaoAtendimento)
        .filter(
            models.ComissaoAtendimento.barbearia_slug
            == tenant_slug,
            models.ComissaoAtendimento.status
            == "pendente",
        )
    )

    if profissional_nome:
        consulta = consulta.filter(
            models.ComissaoAtendimento.profissional_nome
            == profissional_nome
        )

    comissoes = (
        consulta
        .order_by(
            models.ComissaoAtendimento.gerado_em.asc(),
            models.ComissaoAtendimento.id.asc(),
        )
        .all()
    )

    itens = [
        {
            "id": comissao.id,
            "agendamento_id": comissao.agendamento_id,
            "profissional_nome": comissao.profissional_nome,
            "servico": comissao.servico,
            "valor_atendimento": float(
                comissao.valor_atendimento or 0
            ),
            "comissao_tipo": comissao.comissao_tipo,
            "comissao_regra_valor": float(
                comissao.comissao_regra_valor or 0
            ),
            "valor_comissao": float(
                comissao.valor_comissao or 0
            ),
            "status": comissao.status,
            "gerado_em": (
                comissao.gerado_em.isoformat()
                if comissao.gerado_em
                else None
            ),
        }
        for comissao in comissoes
    ]

    total_pendente = round(
        sum(
            float(comissao.valor_comissao or 0)
            for comissao in comissoes
        ),
        2,
    )

    return {
        "tenant_slug": tenant_slug,
        "profissional_nome": profissional_nome,
        "quantidade": len(itens),
        "total_pendente": total_pendente,
        "comissoes": itens,
    }

from datetime import UTC, date, datetime
from pydantic import BaseModel, Field


class NovoRepasseProfissional(BaseModel):
    comissoes_ids: list[int] = Field(min_length=1)
    observacao: str | None = None


def registrar_repasse_profissional(
    db: Session,
    tenant_slug: str,
    dados: NovoRepasseProfissional,
    registrado_por: str | None = None,
) -> dict:
    ids_unicos = list(dict.fromkeys(dados.comissoes_ids))

    comissoes = (
        db.query(models.ComissaoAtendimento)
        .filter(
            models.ComissaoAtendimento.barbearia_slug
            == tenant_slug,
            models.ComissaoAtendimento.id.in_(ids_unicos),
        )
        .order_by(models.ComissaoAtendimento.id.asc())
        .with_for_update()
        .all()
    )

    if len(comissoes) != len(ids_unicos):
        raise ValueError(
            "Uma ou mais comissoes nao foram encontradas para este tenant."
        )

    comissoes_nao_pendentes = [
        comissao.id
        for comissao in comissoes
        if comissao.status != "pendente"
        or comissao.repasse_id is not None
    ]

    if comissoes_nao_pendentes:
        raise ValueError(
            "Uma ou mais comissoes ja foram pagas ou vinculadas a outro repasse."
        )

    profissionais = {
        comissao.profissional_nome
        for comissao in comissoes
    }

    if len(profissionais) != 1:
        raise ValueError(
            "Todas as comissoes do repasse devem pertencer ao mesmo profissional."
        )

    profissional_nome = next(iter(profissionais))

    total = round(
        sum(
            float(comissao.valor_comissao or 0)
            for comissao in comissoes
        ),
        2,
    )

    datas_atendimentos = []

    for comissao in comissoes:
        agendamento = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.id
                == comissao.agendamento_id,
                models.Agendamento.barbearia_slug
                == tenant_slug,
            )
            .first()
        )

        if agendamento and agendamento.data:
            datas_atendimentos.append(
                agendamento.data
            )

    agora = datetime.now(UTC).replace(tzinfo=None)

    repasse = models.RepasseProfissional(
        barbearia_slug=tenant_slug,
        profissional_nome=profissional_nome,
        valor=total,
        periodo_inicio=(
            min(datas_atendimentos)
            if datas_atendimentos
            else None
        ),
        periodo_fim=(
            max(datas_atendimentos)
            if datas_atendimentos
            else None
        ),
        observacao=(
            dados.observacao.strip()
            if dados.observacao
            else None
        ),
        registrado_por=registrado_por,
        pago_em=agora,
    )

    db.add(repasse)
    db.flush()

    for comissao in comissoes:
        comissao.repasse_id = repasse.id
        comissao.status = "pago"
        comissao.pago_em = agora

    db.commit()
    db.refresh(repasse)

    return {
        "id": repasse.id,
        "tenant_slug": repasse.barbearia_slug,
        "profissional_nome": repasse.profissional_nome,
        "valor": float(repasse.valor or 0),
        "periodo_inicio": (
            repasse.periodo_inicio.isoformat()
            if repasse.periodo_inicio
            else None
        ),
        "periodo_fim": (
            repasse.periodo_fim.isoformat()
            if repasse.periodo_fim
            else None
        ),
        "observacao": repasse.observacao,
        "registrado_por": repasse.registrado_por,
        "pago_em": (
            repasse.pago_em.isoformat()
            if repasse.pago_em
            else None
        ),
        "comissoes_ids": [
            comissao.id
            for comissao in comissoes
        ],
        "quantidade_comissoes": len(comissoes),
    }


def listar_repasses_profissionais(
    db: Session,
    tenant_slug: str,
    profissional_nome: str | None = None,
) -> dict:
    consulta = (
        db.query(models.RepasseProfissional)
        .filter(
            models.RepasseProfissional.barbearia_slug
            == tenant_slug
        )
    )

    if profissional_nome:
        consulta = consulta.filter(
            models.RepasseProfissional.profissional_nome
            == profissional_nome
        )

    repasses = (
        consulta
        .order_by(
            models.RepasseProfissional.pago_em.desc(),
            models.RepasseProfissional.id.desc(),
        )
        .all()
    )

    itens = []

    for repasse in repasses:
        quantidade_comissoes = (
            db.query(models.ComissaoAtendimento)
            .filter(
                models.ComissaoAtendimento.barbearia_slug
                == tenant_slug,
                models.ComissaoAtendimento.repasse_id
                == repasse.id,
            )
            .count()
        )

        itens.append(
            {
                "id": repasse.id,
                "profissional_nome": repasse.profissional_nome,
                "valor": float(repasse.valor or 0),
                "periodo_inicio": (
                    repasse.periodo_inicio.isoformat()
                    if repasse.periodo_inicio
                    else None
                ),
                "periodo_fim": (
                    repasse.periodo_fim.isoformat()
                    if repasse.periodo_fim
                    else None
                ),
                "observacao": repasse.observacao,
                "registrado_por": repasse.registrado_por,
                "pago_em": (
                    repasse.pago_em.isoformat()
                    if repasse.pago_em
                    else None
                ),
                "quantidade_comissoes": quantidade_comissoes,
            }
        )

    total_pago = round(
        sum(
            float(repasse.valor or 0)
            for repasse in repasses
        ),
        2,
    )

    return {
        "tenant_slug": tenant_slug,
        "profissional_nome": profissional_nome,
        "quantidade": len(itens),
        "total_pago": total_pago,
        "repasses": itens,
    }


def obter_repasse_profissional(
    db: Session,
    tenant_slug: str,
    repasse_id: int,
) -> dict | None:
    repasse = (
        db.query(models.RepasseProfissional)
        .filter(
            models.RepasseProfissional.id == repasse_id,
            models.RepasseProfissional.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not repasse:
        return None

    comissoes = (
        db.query(models.ComissaoAtendimento)
        .filter(
            models.ComissaoAtendimento.barbearia_slug
            == tenant_slug,
            models.ComissaoAtendimento.repasse_id
            == repasse.id,
        )
        .order_by(
            models.ComissaoAtendimento.id.asc()
        )
        .all()
    )

    itens_comissoes = [
        {
            "id": comissao.id,
            "agendamento_id": comissao.agendamento_id,
            "profissional_nome": comissao.profissional_nome,
            "servico": comissao.servico,
            "valor_atendimento": float(
                comissao.valor_atendimento or 0
            ),
            "comissao_tipo": comissao.comissao_tipo,
            "comissao_regra_valor": float(
                comissao.comissao_regra_valor or 0
            ),
            "valor_comissao": float(
                comissao.valor_comissao or 0
            ),
            "status": comissao.status,
            "gerado_em": (
                comissao.gerado_em.isoformat()
                if comissao.gerado_em
                else None
            ),
            "pago_em": (
                comissao.pago_em.isoformat()
                if comissao.pago_em
                else None
            ),
        }
        for comissao in comissoes
    ]

    return {
        "id": repasse.id,
        "tenant_slug": repasse.barbearia_slug,
        "profissional_nome": repasse.profissional_nome,
        "valor": float(repasse.valor or 0),
        "periodo_inicio": (
            repasse.periodo_inicio.isoformat()
            if repasse.periodo_inicio
            else None
        ),
        "periodo_fim": (
            repasse.periodo_fim.isoformat()
            if repasse.periodo_fim
            else None
        ),
        "observacao": repasse.observacao,
        "registrado_por": repasse.registrado_por,
        "pago_em": (
            repasse.pago_em.isoformat()
            if repasse.pago_em
            else None
        ),
        "criado_em": (
            repasse.criado_em.isoformat()
            if repasse.criado_em
            else None
        ),
        "quantidade_comissoes": len(itens_comissoes),
        "comissoes": itens_comissoes,
    }


def obter_meu_financeiro_profissional(
    db: Session,
    tenant_slug: str,
    profissional_nome: str,
) -> dict:
    """
    Extrato financeiro individual do profissional.

    A identidade do profissional deve vir do contexto autenticado
    da rota. O cliente nunca escolhe outro profissional por query.
    """

    nome = str(profissional_nome or "").strip()

    if not nome:
        raise ValueError(
            "Profissional vinculado nao informado."
        )

    comissoes = (
        db.query(models.ComissaoAtendimento)
        .filter(
            models.ComissaoAtendimento.barbearia_slug
            == tenant_slug,
            models.ComissaoAtendimento.profissional_nome
            == nome,
        )
        .order_by(
            models.ComissaoAtendimento.gerado_em.desc(),
            models.ComissaoAtendimento.id.desc(),
        )
        .all()
    )

    producao_total = round(
        sum(
            float(item.valor_atendimento or 0)
            for item in comissoes
        ),
        2,
    )

    comissao_total = round(
        sum(
            float(item.valor_comissao or 0)
            for item in comissoes
        ),
        2,
    )

    comissoes_pendentes = [
        item
        for item in comissoes
        if item.status == "pendente"
    ]

    comissao_pendente = round(
        sum(
            float(item.valor_comissao or 0)
            for item in comissoes_pendentes
        ),
        2,
    )

    historico = listar_repasses_profissionais(
        db=db,
        tenant_slug=tenant_slug,
        profissional_nome=nome,
    )

    repasses = historico.get("repasses", [])

    ultimo_repasse = (
        repasses[0]
        if repasses
        else None
    )

    itens_pendentes = [
        {
            "id": item.id,
            "agendamento_id": item.agendamento_id,
            "servico": item.servico,
            "valor_atendimento": float(
                item.valor_atendimento or 0
            ),
            "valor_comissao": float(
                item.valor_comissao or 0
            ),
            "comissao_tipo": item.comissao_tipo,
            "comissao_regra_valor": float(
                item.comissao_regra_valor or 0
            ),
            "gerado_em": (
                item.gerado_em.isoformat()
                if item.gerado_em
                else None
            ),
        }
        for item in comissoes_pendentes
    ]

    return {
        "tenant_slug": tenant_slug,
        "profissional": nome,
        "quantidade_atendimentos": len(comissoes),
        "producao_total": producao_total,
        "comissao_total": comissao_total,
        "comissao_pendente": comissao_pendente,
        "total_recebido": round(
            float(historico.get("total_pago") or 0),
            2,
        ),
        "ultimo_repasse": ultimo_repasse,
        "comissoes_pendentes": itens_pendentes,
        "repasses": repasses,
    }

# ==========================================================
# RELATORIO_FINANCEIRO_PERIODO_V1
# ==========================================================

def obter_relatorio_financeiro_periodo(
    db: Session,
    tenant_slug: str,
    data_inicio: date,
    data_fim: date,
    profissional_nome: str | None = None,
) -> dict:
    if data_inicio > data_fim:
        raise ValueError(
            "A data inicial nao pode ser posterior a data final."
        )

    profissional_filtro = (
        profissional_nome.strip()
        if profissional_nome
        else None
    )

    # ------------------------------------------------------
    # ATENDIMENTOS CONCLUIDOS
    # Base do periodo operacional: Agendamento.data
    # ------------------------------------------------------

    consulta_agendamentos = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug,
            models.Agendamento.status
            == "concluido",
            models.Agendamento.data
            >= data_inicio,
            models.Agendamento.data
            <= data_fim,
        )
    )

    if profissional_filtro:
        consulta_agendamentos = (
            consulta_agendamentos.filter(
                models.Agendamento.profissional
                == profissional_filtro
            )
        )

    agendamentos = (
        consulta_agendamentos
        .order_by(
            models.Agendamento.data.asc(),
            models.Agendamento.id.asc(),
        )
        .all()
    )

    ids_agendamentos_periodo = {
        agendamento.id
        for agendamento in agendamentos
    }

    quantidade_atendimentos = len(
        agendamentos
    )

    receita_realizada = round(
        sum(
            float(
                agendamento.valor or 0
            )
            for agendamento in agendamentos
        ),
        2,
    )

    # ------------------------------------------------------
    # COMISSOES
    # A comissao pertence ao atendimento.
    # Portanto, filtramos pelo agendamento do periodo,
    # e nao por gerado_em.
    # ------------------------------------------------------

    consulta_comissoes = (
        db.query(models.ComissaoAtendimento)
        .filter(
            models.ComissaoAtendimento.barbearia_slug
            == tenant_slug
        )
    )

    if profissional_filtro:
        consulta_comissoes = (
            consulta_comissoes.filter(
                models.ComissaoAtendimento.profissional_nome
                == profissional_filtro
            )
        )

    comissoes = (
        consulta_comissoes
        .order_by(
            models.ComissaoAtendimento.id.asc()
        )
        .all()
    )

    comissoes_periodo = [
        comissao
        for comissao in comissoes
        if comissao.agendamento_id
        in ids_agendamentos_periodo
    ]

    comissao_gerada = round(
        sum(
            float(
                comissao.valor_comissao or 0
            )
            for comissao in comissoes_periodo
        ),
        2,
    )

    comissao_paga = round(
        sum(
            float(
                comissao.valor_comissao or 0
            )
            for comissao in comissoes_periodo
            if comissao.status == "pago"
        ),
        2,
    )

    comissao_pendente = round(
        sum(
            float(
                comissao.valor_comissao or 0
            )
            for comissao in comissoes_periodo
            if comissao.status == "pendente"
        ),
        2,
    )

    # ------------------------------------------------------
    # REPASSES
    # Aqui o periodo representa a DATA DO PAGAMENTO.
    # Um repasse pode pagar atendimentos de periodo anterior.
    # ------------------------------------------------------

    consulta_repasses = (
        db.query(models.RepasseProfissional)
        .filter(
            models.RepasseProfissional.barbearia_slug
            == tenant_slug
        )
    )

    if profissional_filtro:
        consulta_repasses = (
            consulta_repasses.filter(
                models.RepasseProfissional.profissional_nome
                == profissional_filtro
            )
        )

    repasses = (
        consulta_repasses
        .order_by(
            models.RepasseProfissional.pago_em.asc(),
            models.RepasseProfissional.id.asc(),
        )
        .all()
    )

    repasses_periodo = []

    for repasse in repasses:
        if not repasse.pago_em:
            continue

        data_pagamento = (
            repasse.pago_em.date()
        )

        if (
            data_inicio
            <= data_pagamento
            <= data_fim
        ):
            repasses_periodo.append(
                repasse
            )

    quantidade_repasses = len(
        repasses_periodo
    )

    total_repasses = round(
        sum(
            float(
                repasse.valor or 0
            )
            for repasse in repasses_periodo
        ),
        2,
    )

    return {
        "tenant_slug": tenant_slug,
        "profissional_nome": profissional_filtro,
        "data_inicio": data_inicio.isoformat(),
        "data_fim": data_fim.isoformat(),
        "quantidade_atendimentos": quantidade_atendimentos,
        "receita_realizada": receita_realizada,
        "comissao_gerada": comissao_gerada,
        "comissao_paga": comissao_paga,
        "comissao_pendente": comissao_pendente,
        "quantidade_repasses": quantidade_repasses,
        "total_repasses": total_repasses,
    }

# ==========================================================
# DATA_ATENDIMENTO_COMISSAO_PENDENTE_V4
#
# Definicao final intencional:
# substitui em runtime a versao anterior da funcao.
# ==========================================================

def listar_comissoes_pendentes(
    db: Session,
    tenant_slug: str,
    profissional_nome: str | None = None,
) -> dict:
    consulta = (
        db.query(models.ComissaoAtendimento)
        .filter(
            models.ComissaoAtendimento.barbearia_slug
            == tenant_slug,
            models.ComissaoAtendimento.status
            == "pendente",
        )
    )

    if profissional_nome:
        consulta = consulta.filter(
            models.ComissaoAtendimento.profissional_nome
            == profissional_nome
        )

    comissoes = (
        consulta
        .order_by(
            models.ComissaoAtendimento.gerado_em.asc(),
            models.ComissaoAtendimento.id.asc(),
        )
        .all()
    )

    ids_agendamentos = [
        comissao.agendamento_id
        for comissao in comissoes
        if comissao.agendamento_id is not None
    ]

    datas_por_agendamento = {}

    if ids_agendamentos:
        agendamentos = (
            db.query(
                models.Agendamento.id,
                models.Agendamento.data,
            )
            .filter(
                models.Agendamento.barbearia_slug
                == tenant_slug,
                models.Agendamento.id.in_(
                    ids_agendamentos
                ),
            )
            .all()
        )

        datas_por_agendamento = {
            agendamento_id: data_atendimento
            for (
                agendamento_id,
                data_atendimento,
            ) in agendamentos
        }

    itens = []

    for comissao in comissoes:
        data_atendimento = (
            datas_por_agendamento.get(
                comissao.agendamento_id
            )
        )

        itens.append(
            {
                "id": comissao.id,
                "agendamento_id": comissao.agendamento_id,
                "profissional_nome": comissao.profissional_nome,
                "servico": comissao.servico,
                "valor_atendimento": float(
                    comissao.valor_atendimento or 0
                ),
                "comissao_tipo": comissao.comissao_tipo,
                "comissao_regra_valor": float(
                    comissao.comissao_regra_valor or 0
                ),
                "valor_comissao": float(
                    comissao.valor_comissao or 0
                ),
                "status": comissao.status,

                "data_atendimento": (
                    data_atendimento.isoformat()
                    if data_atendimento
                    else None
                ),

                "gerado_em": (
                    comissao.gerado_em.isoformat()
                    if comissao.gerado_em
                    else None
                ),
            }
        )

    total_pendente = round(
        sum(
            float(
                comissao.valor_comissao or 0
            )
            for comissao in comissoes
        ),
        2,
    )

    return {
        "tenant_slug": tenant_slug,
        "profissional_nome": profissional_nome,
        "quantidade": len(itens),
        "total_pendente": total_pendente,
        "comissoes": itens,
    }
