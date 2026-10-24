from datetime import date, datetime, timedelta
from services.acesso_tenant_service import validar_acesso_operacional_tenant
from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session
from uuid import uuid4

import models
from services import push_notification_service, push_outbox_service, servico_profissional_service
from repositories import agendamento_repository
from sqlalchemy import and_, or_


class FichaAgendamento(BaseModel):
    cliente_nome: str
    servico: str
    data: str
    horario: str
    valor: float
    profissional: str
    telefone_cliente: str
    servico_id: int | None = None
    profissional_id: int | None = None
    aceita_lembrete_whatsapp: bool = True
    aceita_promocoes_whatsapp: bool = False


class FichaAgendamentoPublico(BaseModel):
    cliente_nome: str
    servico_id: int
    profissional_id: int
    data: str
    horario: str
    telefone_cliente: str
    aceita_lembrete_whatsapp: bool = True
    aceita_promocoes_whatsapp: bool = False



def criar_novo_agendamento_publico(
    db: Session,
    tenant_slug: str,
    dados: FichaAgendamentoPublico,
):
    servico = (
        db.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.id
            == dados.servico_id,
            models.ServicoBarbearia.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not servico:
        raise HTTPException(
            status_code=404,
            detail=(
                "Servico nao encontrado neste "
                "estabelecimento."
            ),
        )

    profissional = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.id
            == dados.profissional_id,
            models.Profissional.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not profissional:
        raise HTTPException(
            status_code=404,
            detail=(
                "Profissional nao encontrado neste "
                "estabelecimento."
            ),
        )

    ficha_interna = FichaAgendamento(
        cliente_nome=dados.cliente_nome,
        servico=servico.nome,
        data=dados.data,
        horario=dados.horario,
        valor=float(servico.preco or 0),
        profissional=profissional.nome,
        telefone_cliente=dados.telefone_cliente,
        servico_id=servico.id,
        profissional_id=profissional.id,
        aceita_lembrete_whatsapp=(
            dados.aceita_lembrete_whatsapp
        ),
        aceita_promocoes_whatsapp=(
            dados.aceita_promocoes_whatsapp
        ),
    )

    return criar_novo_agendamento(
        db=db,
        tenant_slug=tenant_slug,
        dados=ficha_interna,
    )


def criar_novo_agendamento(
    db: Session,
    tenant_slug: str,
    dados: FichaAgendamento,
    agendamento_origem_id: int | None = None,
    commit: bool = True,
):
    empresa = (
        db.query(models.Barbearia)
        .filter(models.Barbearia.slug == tenant_slug)
        .first()
    )

    if not empresa:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento não encontrado.",
        )

    status_assinatura = str(
        getattr(empresa, "status_assinatura", "") or ""
    ).strip().lower()

    status_pagamento = str(
        getattr(empresa, "status_pagamento", "") or ""
    ).strip().lower()

    status_liberados = {
        "trial",
        "teste",
        "trialing",
        "active",
        "em_dia",
        "mercado_pago_aprovado",
    }

    if (
        not empresa.plano_ativo
        and status_assinatura not in status_liberados
        and status_pagamento not in status_liberados
    ):
        raise HTTPException(
            status_code=403,
            detail="Agenda temporariamente indisponível. Assinatura pendente.",
        )

    try:
        data_formatada = datetime.strptime(
            dados.data,
            "%Y-%m-%d",
        ).date()
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Data inválida. Utilize o formato YYYY-MM-DD.",
        )

    if data_formatada < date.today():
        raise HTTPException(
            status_code=422,
            detail="Não é possível agendar para uma data passada.",
        )

    try:
        datetime.strptime(
            dados.horario,
            "%H:%M",
        )
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Horário inválido. Utilize o formato HH:MM.",
        )

    consulta_servico = (
        db.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.barbearia_slug
            == tenant_slug
        )
    )

    if dados.servico_id is not None:
        consulta_servico = consulta_servico.filter(
            models.ServicoBarbearia.id
            == dados.servico_id
        )
    else:
        consulta_servico = consulta_servico.filter(
            models.ServicoBarbearia.nome
            == dados.servico
        )

    servico = consulta_servico.first()

    if not servico:
        raise HTTPException(
            status_code=404,
            detail="Serviço não encontrado neste estabelecimento.",
        )

        validar_acesso_operacional_tenant(
            db,
            tenant_slug,
        )

    consulta_profissional = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.barbearia_slug
            == tenant_slug
        )
    )

    if dados.profissional_id is not None:
        consulta_profissional = (
            consulta_profissional.filter(
                models.Profissional.id
                == dados.profissional_id
            )
        )
    else:
        consulta_profissional = (
            consulta_profissional.filter(
                models.Profissional.nome
                == dados.profissional
            )
        )

    profissional = (
        consulta_profissional
        .with_for_update()
        .first()
    )

    if not profissional:
        raise HTTPException(
            status_code=404,
            detail="Profissional não encontrado neste estabelecimento.",
        )

    profissional_apto = servico_profissional_service.profissional_pode_executar_servico(
        db=db,
        tenant_slug=tenant_slug,
        servico_id=servico.id,
        profissional_id=profissional.id,
    )

    if not profissional_apto:
        raise HTTPException(
            status_code=400,
            detail="Este profissional nao executa o servico selecionado.",
        )

    (
        agendamento_repository
        .bloquear_agenda_profissional_dia(
            db=db,
            tenant_slug=tenant_slug,
            profissional_nome=
                profissional.nome,
            profissional_id=profissional.id,
            data_agendamento=
                data_formatada,
        )
    )

    resultado = obter_horarios_disponiveis(
        db=db,
        tenant_slug=tenant_slug,
        data_agendamento=dados.data,
        duracao_minutos=servico.duracao,
        profissional_nome=profissional.nome,
        profissional_id=profissional.id,
    )

    if dados.horario not in resultado["horarios_disponiveis"]:
        raise HTTPException(
            status_code=409,
            detail="Horário indisponível para este serviço e profissional.",
        )

    novo_agendamento = models.Agendamento(
        codigo_publico=uuid4().hex,
        barbearia_slug=tenant_slug,
        cliente_nome=dados.cliente_nome,
        servico=servico.nome,
        servico_id=servico.id,
        data=data_formatada,
        horario=dados.horario,
        valor=servico.preco,
        profissional=profissional.nome,
        profissional_id=profissional.id,
        telefone_cliente=dados.telefone_cliente,
        aceita_lembrete_whatsapp=dados.aceita_lembrete_whatsapp,
        aceita_promocoes_whatsapp=dados.aceita_promocoes_whatsapp,
        status="confirmado",
        agendamento_origem_id=agendamento_origem_id,
    )

    agendamento_salvo = agendamento_repository.salvar_agendamento(
        db=db,
        agendamento=novo_agendamento,
        commit=False,
    )

    payload_push = (
        push_notification_service
        .montar_payload_novo_agendamento_admin(
            novo_agendamento
        )
    )

    push_outbox_service.criar_ou_obter_evento_outbox(
        db,
        barbearia_slug=tenant_slug,
        chave_idempotencia=(
            "novo-agendamento:"
            f"{novo_agendamento.id}"
        ),
        evento="novo_agendamento",
        agendamento_id=novo_agendamento.id,
        payload=payload_push,
        commit=False,
    )

    if commit:
        db.commit()
        db.refresh(
            novo_agendamento
        )
    else:
        db.flush()

    if isinstance(agendamento_salvo, dict):
        agendamento_salvo["codigo_publico"] = novo_agendamento.codigo_publico
        return agendamento_salvo

    return {
        "barbearia_slug": novo_agendamento.barbearia_slug,
        "cliente_nome": novo_agendamento.cliente_nome,
        "telefone_cliente": novo_agendamento.telefone_cliente,
        "servico": novo_agendamento.servico,
        "servico_id": novo_agendamento.servico_id,
        "profissional": novo_agendamento.profissional,
        "data": (
            novo_agendamento.data.isoformat()
            if hasattr(novo_agendamento.data, "isoformat")
            else str(novo_agendamento.data)
        ),
        "horario": novo_agendamento.horario,
        "valor": novo_agendamento.valor,
        "status": novo_agendamento.status,
        "codigo_publico": novo_agendamento.codigo_publico,
        "id": novo_agendamento.id,
    }



# ==========================================
# MOTOR DE HORÁRIOS DISPONÍVEIS
# ==========================================

def horario_atinge_bloqueio(
    horario: str,
    duracao_minutos: int,
    bloqueio: models.BloqueioAgenda,
) -> bool:
    if bloqueio.dia_inteiro:
        return True

    if not bloqueio.horario_inicio or not bloqueio.horario_fim:
        return False

    inicio_proposto = datetime.strptime(
        horario,
        "%H:%M",
    )

    fim_proposto = inicio_proposto + timedelta(
        minutes=duracao_minutos
    )

    inicio_bloqueio = datetime.strptime(
        bloqueio.horario_inicio,
        "%H:%M",
    )

    fim_bloqueio = datetime.strptime(
        bloqueio.horario_fim,
        "%H:%M",
    )

    return (
        max(inicio_proposto, inicio_bloqueio)
        < min(fim_proposto, fim_bloqueio)
    )

def horario_ainda_pode_ser_agendado(
    data_agendamento: date,
    horario: str,
) -> bool:
    if data_agendamento != date.today():
        return True

    horario_obj = datetime.strptime(
        horario,
        "%H:%M",
    ).time()

    agora = datetime.now().time()

    return horario_obj > agora


def invalidar_confirmacao_cliente_agendamento(
    agendamento: models.Agendamento,
):
    """
    Invalida uma confirmacao ativa do cliente quando
    o compromisso sofre uma alteracao material.

    Alteracoes materiais incluem, quando suportadas:
    data, horario, profissional ou servico.
    """
    agendamento.confirmado_cliente_em = None
    agendamento.confirmacao_cliente_origem = None
    agendamento.confirmacao_solicitada_em = None


def reagendar_agendamento_existente(
    db: Session,
    tenant_slug: str,
    agendamento: models.Agendamento,
    nova_data: str,
    novo_horario: str,
    *,
    commit: bool = True,
):
    try:
        data_formatada = datetime.strptime(
            nova_data,
            "%Y-%m-%d",
        ).date()
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Data invalida. Utilize o formato YYYY-MM-DD.",
        )

    if data_formatada < date.today():
        raise HTTPException(
            status_code=422,
            detail="Nao e possivel reagendar para uma data passada.",
        )

    try:
        datetime.strptime(
            novo_horario,
            "%H:%M",
        )
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Horario invalido. Utilize o formato HH:MM.",
        )

    data_atual = (
        agendamento.data.isoformat()
        if hasattr(
            agendamento.data,
            "isoformat",
        )
        else str(
            agendamento.data
        )
    )

    if (
        data_atual == nova_data
        and str(agendamento.horario) == novo_horario
    ):
        raise HTTPException(
            status_code=422,
            detail=(
                "Escolha uma nova data ou horario "
                "para reagendar."
            ),
        )

    servico = (
        db.query(
            models.ServicoBarbearia
        )
        .filter(
            models.ServicoBarbearia.barbearia_slug
            == tenant_slug,

            models.ServicoBarbearia.nome
            == agendamento.servico,
        )
        .first()
    )

    if not servico:
        raise HTTPException(
            status_code=404,
            detail=(
                "Servico do agendamento "
                "nao encontrado."
            ),
        )

    # A identidade por ID prevalece sobre o nome historico.
    # A busca por nome fica reservada a agendamentos sem ID.
    criterio_profissional = (
        models.Profissional.id == agendamento.profissional_id
        if agendamento.profissional_id is not None
        else models.Profissional.nome == agendamento.profissional
    )

    profissional = (
        db.query(
            models.Profissional
        )
        .filter(
            models.Profissional.barbearia_slug
            == tenant_slug,
            criterio_profissional,
        )
        .first()
    )

    if not profissional:
        raise HTTPException(
            status_code=404,
            detail=(
                "Profissional do agendamento "
                "nao encontrado."
            ),
        )

    profissional_apto = (
        servico_profissional_service
        .profissional_pode_executar_servico(
            db=db,
            tenant_slug=tenant_slug,
            servico_id=servico.id,
            profissional_id=profissional.id,
        )
    )

    if not profissional_apto:
        raise HTTPException(
            status_code=409,
            detail=(
                "O profissional nao esta mais "
                "disponivel para este servico."
            ),
        )

    (
        agendamento_repository
        .bloquear_agenda_profissional_dia(
            db=db,
            tenant_slug=tenant_slug,
            profissional_nome=
                profissional.nome,
            profissional_id=profissional.id,
            data_agendamento=
                data_formatada,
        )
    )

    disponibilidade = obter_horarios_disponiveis(
        db=db,
        tenant_slug=tenant_slug,
        data_agendamento=nova_data,
        duracao_minutos=servico.duracao,
        profissional_nome=profissional.nome,
        profissional_id=profissional.id,
        agendamento_id_ignorar=agendamento.id,
    )

    if (
        novo_horario
        not in disponibilidade[
            "horarios_disponiveis"
        ]
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Horario indisponivel para este "
                "servico e profissional."
            ),
        )

    agendamento.data = data_formatada
    agendamento.horario = novo_horario

    invalidar_confirmacao_cliente_agendamento(
        agendamento
    )

    if commit:
        db.commit()
        db.refresh(
            agendamento
        )
    else:
        db.flush()

    return agendamento



def obter_horarios_disponiveis_por_ids(
    db: Session,
    tenant_slug: str,
    data_agendamento: str,
    servico_id: int,
    profissional_id: int,
):
    servico = (
        db.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.id == servico_id,
            models.ServicoBarbearia.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not servico:
        raise HTTPException(
            status_code=404,
            detail="Servico nao encontrado.",
        )

    profissional = (
        db.query(models.Profissional)
        .filter(
            models.Profissional.id == profissional_id,
            models.Profissional.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not profissional:
        raise HTTPException(
            status_code=404,
            detail="Profissional nao encontrado.",
        )

    profissional_apto = (
        servico_profissional_service
        .profissional_pode_executar_servico(
            db=db,
            tenant_slug=tenant_slug,
            servico_id=servico.id,
            profissional_id=profissional.id,
        )
    )

    if not profissional_apto:
        raise HTTPException(
            status_code=409,
            detail=(
                "Este profissional nao executa "
                "o servico selecionado."
            ),
        )

    resultado = obter_horarios_disponiveis(
        db=db,
        tenant_slug=tenant_slug,
        data_agendamento=data_agendamento,
        duracao_minutos=servico.duracao,
        profissional_nome=profissional.nome,
        profissional_id=profissional.id,
    )

    return {
        **resultado,
        "servico_id": servico.id,
        "profissional_id": profissional.id,
    }


def obter_horarios_disponiveis(
    db: Session,
    tenant_slug: str,
    data_agendamento: str,
    duracao_minutos: int,
    profissional_nome: str,
    agendamento_id_ignorar: int | None = None,
    profissional_id: int | None = None,
):
    if duracao_minutos <= 0:
        raise HTTPException(
            status_code=422,
            detail="A duração do serviço deve ser maior que zero.",
        )

    try:
        data_alvo = datetime.strptime(
            data_agendamento,
            "%Y-%m-%d",
        ).date()
        validar_acesso_operacional_tenant(
            db,
            tenant_slug,
        )
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Data inválida. Utilize o formato YYYY-MM-DD.",
        )

    if data_alvo < date.today():
        return {
            "horarios_disponiveis": []
        }

    config = (
        db.query(models.ConfiguracaoAgenda)
        .filter(
            models.ConfiguracaoAgenda.barbearia_slug == tenant_slug
        )
        .first()
    )

    abertura = config.hora_abertura if config else 9
    fechamento = config.hora_fechamento if config else 18

    # O ID identifica as reservas novas.
    # O nome continua protegendo reservas antigas sem ID.
    criterio_profissional = (
        or_(
            models.Agendamento.profissional_id == profissional_id,
            and_(
                models.Agendamento.profissional_id.is_(None),
                models.Agendamento.profissional == profissional_nome,
            ),
        )
        if profissional_id is not None
        else models.Agendamento.profissional == profissional_nome
    )

    consulta_agendamentos = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug == tenant_slug,
            criterio_profissional,
            models.Agendamento.data == data_alvo,
            models.Agendamento.status != "cancelado",
        )
    )

    if agendamento_id_ignorar is not None:
        consulta_agendamentos = (
            consulta_agendamentos
            .filter(
                models.Agendamento.id
                != agendamento_id_ignorar
            )
        )

    agendamentos = consulta_agendamentos.all()

    bloqueios = (
        db.query(models.BloqueioAgenda)
        .filter(
            models.BloqueioAgenda.barbearia_slug == tenant_slug,
            models.BloqueioAgenda.data == data_alvo,
        )
        .all()
    )

    bloqueios_relevantes = [
        bloqueio
        for bloqueio in bloqueios
        if (
            not bloqueio.profissional
            or bloqueio.profissional == profissional_nome
        )
    ]

    intervalos_ocupados = []

    for agendamento in agendamentos:
        servico = None

        if agendamento.servico_id is not None:
            servico = (
                db.query(models.ServicoBarbearia)
                .filter(
                    models.ServicoBarbearia.id
                    == agendamento.servico_id,
                    models.ServicoBarbearia.barbearia_slug
                    == tenant_slug,
                )
                .first()
            )

        if servico is None:
            servico = (
                db.query(models.ServicoBarbearia)
                .filter(
                    models.ServicoBarbearia.barbearia_slug
                    == tenant_slug,
                    models.ServicoBarbearia.nome
                    == agendamento.servico,
                )
                .first()
            )

        duracao_ocupada = (
            servico.duracao
            if servico
            else 30
        )

        inicio_existente = datetime.strptime(
            agendamento.horario,
            "%H:%M",
        )

        fim_existente = inicio_existente + timedelta(
            minutes=duracao_ocupada
        )

        intervalos_ocupados.append(
            (
                inicio_existente,
                fim_existente,
            )
        )

    hora_atual = datetime.strptime(
        f"{abertura:02d}:00",
        "%H:%M",
    )

    hora_fim = datetime.strptime(
        f"{fechamento:02d}:00",
        "%H:%M",
    )

    passo_grade = timedelta(
        minutes=duracao_minutos
    )

    horarios_livres = []

    while hora_atual + passo_grade <= hora_fim:
        inicio_proposto = hora_atual
        fim_proposto = hora_atual + passo_grade

        existe_colisao = any(
            max(inicio_proposto, inicio_existente)
            < min(fim_proposto, fim_existente)
            for inicio_existente, fim_existente
            in intervalos_ocupados
        )

        if not existe_colisao:
            horario_formatado = hora_atual.strftime(
                "%H:%M"
            )

            existe_bloqueio = any(
                horario_atinge_bloqueio(
                    horario_formatado,
                    duracao_minutos,
                    bloqueio,
                )
                for bloqueio in bloqueios_relevantes
            )

            if (
                not existe_bloqueio
                and horario_ainda_pode_ser_agendado(
                    data_alvo,
                    horario_formatado,
                )
            ):
                horarios_livres.append(
                    horario_formatado
                )

        hora_atual += passo_grade

    return {
        "horarios_disponiveis": horarios_livres
    }
