from datetime import date, datetime, timedelta, UTC
from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from services.trial_service import tenant_pode_receber_agendamento

from settings import get_settings
from services.acesso_empresa_service import validar_empresa_pode_operar
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
import models
from database import SessaoLocal
from security import validar_tenant_logado, obter_contexto_usuario_logado
from services import agendamento_service, push_notification_service, push_outbox_service
from services import comissao_service
from pydantic import BaseModel

router = APIRouter()

STATUS_AGENDAMENTO_PERMITIDOS = {
    "confirmado",
    "concluido",
    "cancelado",
    "faltou",
}

COOLDOWN_SOLICITACAO_CONFIRMACAO_MINUTOS = 15


class CancelarAgendamentoCliente(BaseModel):
    telefone_cliente: str
    motivo_cancelamento: str | None = None


class ConfirmarPresencaCliente(BaseModel):
    telefone_cliente: str


class ReagendarAgendamentoCliente(BaseModel):
    telefone_cliente: str
    data: str
    horario: str


class CriarAvaliacaoAtendimentoCliente(BaseModel):
    telefone_cliente: str
    nota: int
    comentario: str | None = None

class AtualizarStatusRecuperacaoAvaliacao(BaseModel):
    status: str


class AtualizarStatusAgendamento(BaseModel):
    status: str

class CancelarAgendamentoAdmin(BaseModel):
    motivo_cancelamento: str

class AtualizarObservacaoInternaAgendamento(BaseModel):
    observacao_interna: str = ""


class CriarAgendamentoRevenueRecoveryAdmin(BaseModel):
    data: str
    horario: str

# ==========================================
# DEPENDÊNCIA DO BANCO DE DADOS
# ==========================================

def get_db():
    db = SessaoLocal()
    try:
        yield db
    finally:
        db.close()


# ==========================================
# 1. ROTA PÚBLICA: CONSULTAR HORÁRIOS
# ==========================================

@router.get("/api/{tenant_slug}/horarios/{data}/{duracao_minutos}/{profissional}")
def consultar_horarios_livres(
    tenant_slug: str,
    data: str,
    duracao_minutos: int,
    profissional: str,
    db: Session = Depends(get_db),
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

    validar_empresa_pode_operar(
        db=db,
        empresa=empresa,
    )

    return agendamento_service.obter_horarios_disponiveis(
        db=db,
        tenant_slug=tenant_slug,
        data_agendamento=data,
        duracao_minutos=duracao_minutos,
        profissional_nome=profissional,
    )

@router.get(
    "/api/{tenant_slug}/horarios/{data}/"
    "servicos/{servico_id}/"
    "profissionais/{profissional_id}"
)
def consultar_horarios_livres_por_ids(
    tenant_slug: str,
    data: str,
    servico_id: int,
    profissional_id: int,
    db: Session = Depends(get_db),
):
    empresa = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.slug == tenant_slug
        )
        .first()
    )

    if not empresa:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado.",
        )

    validar_empresa_pode_operar(
        db=db,
        empresa=empresa,
    )

    return (
        agendamento_service
        .obter_horarios_disponiveis_por_ids(
            db=db,
            tenant_slug=tenant_slug,
            data_agendamento=data,
            servico_id=servico_id,
            profissional_id=profissional_id,
        )
    )


# ==========================================
# 2. ROTA PÚBLICA: CRIAR AGENDAMENTO
# ==========================================

@router.post("/api/{tenant_slug}/agendar")
def confirmar_agendamento(
    tenant_slug: str,
    dados: agendamento_service.FichaAgendamentoPublico,
    db: Session = Depends(get_db),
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

    validar_empresa_pode_operar(
        db=db,
        empresa=empresa,
    )

    # A reserva deve ser persistida antes da emissao.
    resultado = (
        agendamento_service
        .criar_novo_agendamento_publico(
            db=db,
            tenant_slug=tenant_slug,
            dados=dados,
        )
    )

    if not isinstance(resultado, dict):
        return resultado

    configuracao = get_settings()

    chave_acesso = (
        configuracao.cliente_acesso_individual_secret_key
    )

    if not isinstance(chave_acesso, str) or not chave_acesso.strip():
        return resultado

    codigo_publico = resultado.get("codigo_publico")

    if not codigo_publico:
        return resultado

    from services.acesso_individual_cliente_service import (
        gerar_credencial_acesso_individual,
    )

    credencial = gerar_credencial_acesso_individual(
        tenant_slug=tenant_slug,
        codigo_publico=codigo_publico,
        chave_secreta=chave_acesso,
        validade_segundos=900,
    )

    return {
        **resultado,
        "acesso_individual": {
            "credencial": credencial,
            "expires_in": 900,
        },
    }


# ==========================================
# 3. FUNÇÃO AUXILIAR: SERIALIZAR AGENDAMENTO
# ==========================================

def serializar_avaliacao_atendimento_publica(
    avaliacao: models.AvaliacaoAtendimento | None,
) -> dict | None:
    if not avaliacao:
        return None

    return {
        "nota": avaliacao.nota,
        "comentario": avaliacao.comentario,
        "criado_em": (
            avaliacao.criado_em.isoformat()
            if avaliacao.criado_em
            else None
        ),
    }


def serializar_agendamento_publico(
    agendamento: models.Agendamento,
) -> dict:
    return {
        "id": agendamento.id,
        "codigo_publico": agendamento.codigo_publico,
        "cliente_nome": agendamento.cliente_nome,
        "servico": agendamento.servico,
        "profissional": agendamento.profissional,
        "data": (
            agendamento.data.isoformat()
            if hasattr(agendamento.data, "isoformat")
            else str(agendamento.data)
        ),
        "horario": agendamento.horario,
        "valor": float(agendamento.valor or 0),
        "status": agendamento.status or "confirmado",
        "confirmado_cliente_em": (
            agendamento.confirmado_cliente_em.isoformat()
            if agendamento.confirmado_cliente_em
            else None
        ),
        "confirmacao_cliente_origem": (
            agendamento.confirmacao_cliente_origem
        ),
        "motivo_cancelamento": agendamento.motivo_cancelamento,
        "cancelado_por": agendamento.cancelado_por,
        "cancelado_em": (
            agendamento.cancelado_em.isoformat()
            if agendamento.cancelado_em
            else None
        ),
    }


def obter_configuracao_cancelamento(
    db: Session,
    tenant_slug: str,
) -> int:
    configuracao = (
        db.query(models.ConfiguracaoAgenda)
        .filter(
            models.ConfiguracaoAgenda.barbearia_slug == tenant_slug
        )
        .first()
    )

    if not configuracao:
        return 3

    return int(
        configuracao.limite_cancelamento_horas
        if configuracao.limite_cancelamento_horas is not None
        else 3
    )


def obter_data_hora_agendamento(
    agendamento: models.Agendamento,
) -> datetime:
    try:
        horario = datetime.strptime(
            agendamento.horario,
            "%H:%M",
        ).time()

        return datetime.combine(
            agendamento.data,
            horario,
        )

    except Exception:
        raise HTTPException(
            status_code=500,
            detail="Horário do agendamento está inválido.",
        )


def calcular_permissao_cancelamento_cliente(
    agendamento: models.Agendamento,
    limite_cancelamento_horas: int,
) -> dict:
    status = agendamento.status or "confirmado"
    agora = datetime.now()
    data_hora_agendada = obter_data_hora_agendamento(agendamento)

    if status == "cancelado":
        return {
            "pode_cancelar": False,
            "motivo": "Este agendamento já está cancelado.",
        }

    if status in ["concluido", "faltou"]:
        return {
            "pode_cancelar": False,
            "motivo": "Este agendamento não pode mais ser cancelado.",
        }

    if agora >= data_hora_agendada:
        return {
            "pode_cancelar": False,
            "motivo": "Este agendamento já passou.",
        }

    prazo_limite = data_hora_agendada - timedelta(
        hours=max(0, limite_cancelamento_horas)
    )

    if agora > prazo_limite:
        return {
            "pode_cancelar": False,
            "motivo": (
                "O prazo para cancelamento online expirou. "
                "Entre em contato com o estabelecimento."
            ),
        }

    return {
        "pode_cancelar": True,
        "motivo": "",
    }

def calcular_permissao_reagendamento_cliente(
    agendamento: models.Agendamento,
    limite_reagendamento_horas: int,
) -> dict:
    status = (
        agendamento.status
        or "confirmado"
    )

    agora = datetime.now()

    data_hora_agendada = (
        obter_data_hora_agendamento(
            agendamento
        )
    )

    if status == "cancelado":
        return {
            "pode_reagendar": False,
            "motivo_reagendamento":
                "Este agendamento ja esta cancelado.",
        }

    if status in [
        "concluido",
        "faltou",
    ]:
        return {
            "pode_reagendar": False,
            "motivo_reagendamento":
                "Este agendamento nao pode mais ser reagendado.",
        }

    if agora >= data_hora_agendada:
        return {
            "pode_reagendar": False,
            "motivo_reagendamento":
                "Este agendamento ja passou.",
        }

    prazo_limite = (
        data_hora_agendada
        - timedelta(
            hours=max(
                0,
                limite_reagendamento_horas,
            )
        )
    )

    if agora > prazo_limite:
        return {
            "pode_reagendar": False,
            "motivo_reagendamento": (
                "O prazo para reagendamento online "
                "expirou. Entre em contato com "
                "o estabelecimento."
            ),
        }

    return {
        "pode_reagendar": True,
        "motivo_reagendamento": "",
    }


def serializar_agendamento_admin(
    agendamento: models.Agendamento,
    incluir_valor: bool = True,
) -> dict:
    return {
        "id": agendamento.id,
        "codigo_publico":
            agendamento.codigo_publico,
        "cliente_nome":
            agendamento.cliente_nome,
        "telefone_cliente":
            agendamento.telefone_cliente,
        "status":
            agendamento.status
            or "confirmado",
        "servico":
            agendamento.servico,
        "profissional":
            agendamento.profissional,
        "data": (
            agendamento.data.isoformat()
            if hasattr(
                agendamento.data,
                "isoformat",
            )
            else str(agendamento.data)
        ),
        "horario":
            agendamento.horario,
        "valor": (
            float(
                agendamento.valor
                or 0
            )
            if incluir_valor
            else None
        ),
        "aceita_lembrete_whatsapp": bool(
            agendamento
            .aceita_lembrete_whatsapp
        ),
        "aceita_promocoes_whatsapp": bool(
            agendamento
            .aceita_promocoes_whatsapp
        ),
        "confirmado_cliente_em": (
            agendamento.confirmado_cliente_em.isoformat()
            if agendamento.confirmado_cliente_em
            else None
        ),
        "confirmacao_cliente_origem":
            agendamento.confirmacao_cliente_origem,

        "confirmacao_solicitada_em": (
            agendamento.confirmacao_solicitada_em.isoformat()
            if agendamento.confirmacao_solicitada_em
            else None
        ),
        "motivo_cancelamento":
            agendamento.motivo_cancelamento,
        "cancelado_por":
            agendamento.cancelado_por,
        "cancelado_em": (
            agendamento
            .cancelado_em
            .isoformat()
            if agendamento.cancelado_em
            else None
        ),
        "observacao_interna":
            agendamento.observacao_interna,
    }


# ==========================================
# 4. ROTA ADMIN: LISTAR AGENDA E FATURAMENTO
# ==========================================

@router.get("/api/{tenant_slug}/admin/agendamentos")
def listar_agendamentos_admin(
    tenant_slug: str,
    data_inicio: Optional[date] = Query(
        default=None
    ),
    data_fim: Optional[date] = Query(
        default=None
    ),
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    consulta = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug
        )
    )

    if data_inicio:
        consulta = consulta.filter(
            models.Agendamento.data
            >= data_inicio
        )

    if data_fim:
        consulta = consulta.filter(
            models.Agendamento.data
            <= data_fim
        )

    papel_operacional = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = (
        contexto_usuario.get("permissoes")
        or []
    )

    acesso_total = (
        "*" in permissoes
        or papel_operacional == "gestor"
    )

    pode_ver_agenda_geral = (
        acesso_total
        or "ver_agenda_geral"
        in permissoes
    )

    pode_ver_agenda_propria = (
        papel_operacional == "prestador"
        and "ver_agenda_propria"
        in permissoes
    )

    if not (
        pode_ver_agenda_geral
        or pode_ver_agenda_propria
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao "
                "para visualizar a agenda."
            ),
        )

    pode_ver_financeiro_geral = (
        acesso_total
        or "ver_financeiro_geral"
        in permissoes
    )

    pode_ver_financeiro_proprio = (
        papel_operacional == "prestador"
        and (
            "ver_financeiro_proprio"
            in permissoes
            or "ver_comissao_propria"
            in permissoes
        )
    )

    pode_ver_valores = (
        pode_ver_financeiro_geral
        or pode_ver_financeiro_proprio
    )

    profissional_vinculado = str(
        contexto_usuario.get(
            "profissional_nome"
        )
        or ""
    ).strip()

    if papel_operacional == "prestador":
        if not profissional_vinculado:
            return {
                "total_agendamentos": 0,
                "faturamento_previsto": (
                    0
                    if pode_ver_valores
                    else None
                ),
                "agendamentos": [],
            }

        consulta = consulta.filter(
            models.Agendamento.profissional
            == profissional_vinculado
        )

    agendamentos = (
        consulta
        .order_by(
            models.Agendamento.data.desc(),
            models.Agendamento.horario.desc(),
        )
        .all()
    )

    agendamentos_faturaveis = [
        agendamento
        for agendamento in agendamentos
        if (
            agendamento.status
            or "confirmado"
        )
        in [
            "confirmado",
            "concluido",
        ]
    ]

    faturamento_previsto = (
        sum(
            float(
                agendamento.valor
                or 0
            )
            for agendamento
            in agendamentos_faturaveis
        )
        if pode_ver_valores
        else None
    )

    return {
        "total_agendamentos":
            len(agendamentos),

        "faturamento_previsto":
            faturamento_previsto,

        "agendamentos": [
            serializar_agendamento_admin(
                agendamento,
                incluir_valor=
                    pode_ver_valores,
            )
            for agendamento
            in agendamentos
        ],
    }


@router.get(
    "/api/{tenant_slug}/admin/revenue-recovery/"
    "{agendamento_id}/horarios"
)
def listar_horarios_revenue_recovery_admin(
    tenant_slug: str,
    agendamento_id: int,
    data: str = Query(...),
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    permissoes = (
        contexto_usuario.get("permissoes")
        or []
    )

    papel_operacional = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    acesso_total = (
        "*" in permissoes
        or papel_operacional == "gestor"
    )

    if (
        not acesso_total
        and "criar_agendamento"
        not in permissoes
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "criar agendamento."
            ),
        )

    agendamento_origem = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == agendamento_id,
            models.Agendamento.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not agendamento_origem:
        raise HTTPException(
            status_code=404,
            detail=(
                "Agendamento de origem "
                "nao encontrado."
            ),
        )

    status_origem = str(
        agendamento_origem.status
        or "confirmado"
    ).strip().lower()

    if status_origem not in {
        "cancelado",
        "faltou",
    }:
        raise HTTPException(
            status_code=409,
            detail=(
                "Somente agendamentos "
                "cancelados ou marcados como "
                "falta podem ser recuperados."
            ),
        )

    nova_data = str(
        data or ""
    ).strip()

    if not nova_data:
        raise HTTPException(
            status_code=422,
            detail="Informe a nova data.",
        )

    servico = (
        db.query(models.ServicoBarbearia)
        .filter(
            models.ServicoBarbearia.barbearia_slug
            == tenant_slug,
            models.ServicoBarbearia.nome
            == agendamento_origem.servico,
        )
        .first()
    )

    if not servico:
        raise HTTPException(
            status_code=404,
            detail=(
                "Servico do agendamento de "
                "origem nao foi encontrado "
                "no catalogo atual."
            ),
        )

    profissional = str(
        agendamento_origem.profissional
        or ""
    ).strip()

    if not profissional:
        raise HTTPException(
            status_code=422,
            detail=(
                "Agendamento de origem sem "
                "profissional definido."
            ),
        )

    resultado = (
        agendamento_service
        .obter_horarios_disponiveis(
            db=db,
            tenant_slug=tenant_slug,
            data_agendamento=nova_data,
            duracao_minutos=servico.duracao,
            profissional_nome=profissional,
        )
    )

    return {
        "agendamento_origem_id":
            agendamento_origem.id,
        "servico": servico.nome,
        "duracao_minutos":
            servico.duracao,
        "profissional": profissional,
        "data": nova_data,
        "horarios_disponiveis":
            resultado.get(
                "horarios_disponiveis",
                [],
            ),
    }


@router.post(
    "/api/{tenant_slug}/admin/revenue-recovery/"
    "{agendamento_id}/agendar",
    status_code=201,
)
def criar_agendamento_revenue_recovery_admin(
    tenant_slug: str,
    agendamento_id: int,
    dados: CriarAgendamentoRevenueRecoveryAdmin,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    permissoes = (
        contexto_usuario.get("permissoes")
        or []
    )

    papel_operacional = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    acesso_total = (
        "*" in permissoes
        or papel_operacional == "gestor"
    )

    if (
        not acesso_total
        and "criar_agendamento"
        not in permissoes
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "criar agendamento."
            ),
        )

    nova_data = str(
        dados.data or ""
    ).strip()

    novo_horario = str(
        dados.horario or ""
    ).strip()

    if not nova_data or not novo_horario:
        raise HTTPException(
            status_code=422,
            detail=(
                "Informe data e horario para "
                "a recuperacao."
            ),
        )

    agendamento_origem = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == agendamento_id,
            models.Agendamento.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not agendamento_origem:
        raise HTTPException(
            status_code=404,
            detail=(
                "Agendamento de origem "
                "nao encontrado."
            ),
        )

    recovery_existente = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug,
            models.Agendamento.agendamento_origem_id
            == agendamento_origem.id,
        )
        .first()
    )

    if recovery_existente:
        raise HTTPException(
            status_code=409,
            detail=(
                "Esta oportunidade ja possui "
                "um agendamento de recuperacao."
            ),
        )

    status_origem = str(
        agendamento_origem.status
        or "confirmado"
    ).strip().lower()

    if status_origem not in {
        "cancelado",
        "faltou",
    }:
        raise HTTPException(
            status_code=409,
            detail=(
                "Somente agendamentos "
                "cancelados ou marcados como "
                "falta podem ser recuperados."
            ),
        )

    data_origem = (
        agendamento_origem.data.isoformat()
        if hasattr(
            agendamento_origem.data,
            "isoformat",
        )
        else str(
            agendamento_origem.data
            or ""
        )
    )

    horario_origem = str(
        agendamento_origem.horario
        or ""
    ).strip()

    if (
        nova_data == data_origem
        and novo_horario == horario_origem
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Escolha um novo horario "
                "para recuperar esta "
                "oportunidade."
            ),
        )

    ficha = (
        agendamento_service.FichaAgendamento(
            cliente_nome=
                agendamento_origem.cliente_nome,
            telefone_cliente=
                agendamento_origem.telefone_cliente,
            servico=
                agendamento_origem.servico,
            profissional=
                agendamento_origem.profissional,
            data=nova_data,
            horario=novo_horario,
            valor=float(
                agendamento_origem.valor
                or 0
            ),
            aceita_lembrete_whatsapp=bool(
                agendamento_origem
                .aceita_lembrete_whatsapp
            ),
            aceita_promocoes_whatsapp=bool(
                agendamento_origem
                .aceita_promocoes_whatsapp
            ),
        )
    )

    novo_agendamento = (
        agendamento_service
        .criar_novo_agendamento(
            db=db,
            tenant_slug=tenant_slug,
            dados=ficha,
            agendamento_origem_id=(
                agendamento_origem.id
            ),
        )
    )

    return {
        "mensagem": (
            "Oportunidade convertida em "
            "novo agendamento."
        ),
        "origem": {
            "id": agendamento_origem.id,
            "status": status_origem,
        },
        "agendamento": novo_agendamento,
    }


def obter_contexto_mutacao_agendamento_admin(
    contexto_usuario: dict,
) -> dict:
    papel = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = {
        str(permissao).strip()
        for permissao
        in (
            contexto_usuario.get("permissoes")
            or []
        )
        if str(permissao).strip()
    }

    profissional_vinculado = str(
        contexto_usuario.get(
            "profissional_nome"
        )
        or ""
    ).strip()

    acesso_total = (
        papel == "gestor"
        or "*" in permissoes
    )

    pode_ver_financeiro = (
        acesso_total
        or "ver_financeiro_geral"
        in permissoes
        or (
            papel == "prestador"
            and (
                "ver_financeiro_proprio"
                in permissoes
                or "ver_comissao_propria"
                in permissoes
            )
        )
    )

    return {
        "papel": papel,
        "permissoes": permissoes,
        "profissional_vinculado":
            profissional_vinculado,
        "acesso_total": acesso_total,
        "pode_ver_financeiro":
            pode_ver_financeiro,
    }


def validar_escopo_mutacao_agendamento_admin(
    contexto: dict,
    agendamento: models.Agendamento,
) -> None:
    if contexto["papel"] != "prestador":
        return

    profissional_vinculado = (
        contexto["profissional_vinculado"]
    )

    if not profissional_vinculado:
        raise HTTPException(
            status_code=403,
            detail=(
                "Prestador sem profissional "
                "vinculado."
            ),
        )

    if (
        agendamento.profissional
        != profissional_vinculado
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Prestador so pode alterar "
                "agendamentos proprios."
            ),
        )


def possui_permissao_mutacao_agendamento_admin(
    contexto: dict,
    *permissoes_aceitas: str,
) -> bool:
    if contexto["acesso_total"]:
        return True

    permissoes = contexto["permissoes"]

    if "gerenciar_agenda" in permissoes:
        return True

    return any(
        permissao in permissoes
        for permissao
        in permissoes_aceitas
    )


def validar_permissao_status_agendamento_admin(
    contexto: dict,
    novo_status: str,
) -> None:
    permissoes_por_status = {
        "concluido": (
            "concluir_agendamento",
        ),
        "faltou": (
            "marcar_falta",
        ),
        "cancelado": (
            "cancelar_agendamento",
        ),
        "confirmado": (
            "editar_agendamento",
        ),
    }

    permissoes_aceitas = (
        permissoes_por_status.get(
            novo_status,
            ("editar_agendamento",),
        )
    )

    if not possui_permissao_mutacao_agendamento_admin(
        contexto,
        *permissoes_aceitas,
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "alterar o status do agendamento."
            ),
        )


@router.put("/api/{tenant_slug}/admin/agendamentos/{agendamento_id}/status")
def atualizar_status_agendamento_admin(
    tenant_slug: str,
    agendamento_id: int,
    dados: AtualizarStatusAgendamento,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(validar_tenant_logado),
    contexto_usuario: dict = Depends(obter_contexto_usuario_logado),
):
    novo_status = dados.status.strip().lower()

    if novo_status not in STATUS_AGENDAMENTO_PERMITIDOS:
        raise HTTPException(
            status_code=422,
            detail="Status de agendamento invalido.",
        )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id == agendamento_id,
            models.Agendamento.barbearia_slug == tenant_slug,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        )

    contexto_mutacao = (
        obter_contexto_mutacao_agendamento_admin(
            contexto_usuario
        )
    )

    validar_permissao_status_agendamento_admin(
        contexto_mutacao,
        novo_status,
    )

    validar_escopo_mutacao_agendamento_admin(
        contexto_mutacao,
        agendamento,
    )

    status_anterior = (
        agendamento.status or "confirmado"
    )

    agendamento.status = novo_status

    if novo_status != "cancelado":
        agendamento.motivo_cancelamento = None
        agendamento.cancelado_por = None
        agendamento.cancelado_em = None

    if (
        novo_status == "concluido"
        and status_anterior != "concluido"
    ):
        comissao_service.gerar_comissao_atendimento_se_necessario(
            db,
            agendamento,
        )

    db.commit()
    db.refresh(agendamento)

    return {
        "mensagem": "Status atualizado com sucesso.",
        "agendamento": serializar_agendamento_admin(
            agendamento,
            incluir_valor=(
                contexto_mutacao[
                    "pode_ver_financeiro"
                ]
            ),
        ),
    }


@router.put(
    "/api/{tenant_slug}/admin/agendamentos/"
    "{agendamento_id}/solicitacao-confirmacao"
)
def registrar_solicitacao_confirmacao_admin(
    tenant_slug: str,
    agendamento_id: int,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id
            == agendamento_id,
            models.Agendamento.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        )

    contexto_mutacao = (
        obter_contexto_mutacao_agendamento_admin(
            contexto_usuario
        )
    )

    if not possui_permissao_mutacao_agendamento_admin(
        contexto_mutacao,
        "editar_agendamento",
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "solicitar confirmacao."
            ),
        )

    validar_escopo_mutacao_agendamento_admin(
        contexto_mutacao,
        agendamento,
    )

    status = str(
        agendamento.status or "confirmado"
    ).strip().lower()

    if status != "confirmado":
        raise HTTPException(
            status_code=409,
            detail=(
                "Somente agendamentos confirmados "
                "podem receber solicitacao."
            ),
        )

    if agendamento.confirmado_cliente_em:
        raise HTTPException(
            status_code=409,
            detail=(
                "O cliente ja confirmou "
                "a presenca."
            ),
        )

    agora = datetime.now(UTC).replace(
        tzinfo=None
    )

    solicitado_em = (
        agendamento.confirmacao_solicitada_em
    )

    if solicitado_em:
        decorrido_segundos = max(
            0,
            (agora - solicitado_em).total_seconds(),
        )

        cooldown_segundos = (
            COOLDOWN_SOLICITACAO_CONFIRMACAO_MINUTOS
            * 60
        )

        if decorrido_segundos < cooldown_segundos:
            restante_segundos = (
                cooldown_segundos
                - decorrido_segundos
            )

            restante_minutos = max(
                1,
                int(
                    (
                        restante_segundos
                        + 59
                    )
                    // 60
                ),
            )

            raise HTTPException(
                status_code=409,
                detail=(
                    "Aguarde "
                    f"{restante_minutos} min "
                    "antes de solicitar novamente."
                ),
            )

    agendamento.confirmacao_solicitada_em = agora

    db.commit()
    db.refresh(agendamento)

    return {
        "mensagem": (
            "Solicitacao de confirmacao registrada."
        ),
        "agendamento":
            serializar_agendamento_admin(
                agendamento,
                incluir_valor=(
                    contexto_mutacao[
                        "pode_ver_financeiro"
                    ]
                ),
            ),
    }


@router.put("/api/{tenant_slug}/admin/agendamentos/{agendamento_id}/cancelar")
def cancelar_agendamento_admin(
    tenant_slug: str,
    agendamento_id: int,
    dados: CancelarAgendamentoAdmin,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    motivo = dados.motivo_cancelamento.strip()

    if not motivo:
        raise HTTPException(
            status_code=422,
            detail="Informe o motivo do cancelamento.",
        )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id == agendamento_id,
            models.Agendamento.barbearia_slug == tenant_slug,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento não encontrado.",
        )

    contexto_mutacao = (
        obter_contexto_mutacao_agendamento_admin(
            contexto_usuario
        )
    )

    if not possui_permissao_mutacao_agendamento_admin(
        contexto_mutacao,
        "cancelar_agendamento",
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "cancelar agendamento."
            ),
        )

    validar_escopo_mutacao_agendamento_admin(
        contexto_mutacao,
        agendamento,
    )

    agendamento.status = "cancelado"
    agendamento.motivo_cancelamento = motivo
    agendamento.cancelado_por = "admin"
    agendamento.cancelado_em = datetime.now(UTC).replace(tzinfo=None)

    db.commit()
    db.refresh(agendamento)

    return {
        "mensagem": "Agendamento cancelado com sucesso.",
        "agendamento": serializar_agendamento_admin(
            agendamento,
            incluir_valor=(
                contexto_mutacao[
                    "pode_ver_financeiro"
                ]
            ),
        ),
    }


@router.put("/api/{tenant_slug}/admin/agendamentos/{agendamento_id}/observacao")
def atualizar_observacao_interna_agendamento(
    tenant_slug: str,
    agendamento_id: int,
    dados: AtualizarObservacaoInternaAgendamento,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.id == agendamento_id,
            models.Agendamento.barbearia_slug == tenant_slug,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento não encontrado.",
        )

    contexto_mutacao = (
        obter_contexto_mutacao_agendamento_admin(
            contexto_usuario
        )
    )

    if not possui_permissao_mutacao_agendamento_admin(
        contexto_mutacao,
        "editar_agendamento",
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "editar agendamento."
            ),
        )

    validar_escopo_mutacao_agendamento_admin(
        contexto_mutacao,
        agendamento,
    )

    agendamento.observacao_interna = (
        dados.observacao_interna.strip()
    )

    db.commit()
    db.refresh(agendamento)

    return {
        "mensagem": "Observação interna atualizada com sucesso.",
        "agendamento": serializar_agendamento_admin(
            agendamento,
            incluir_valor=(
                contexto_mutacao[
                    "pode_ver_financeiro"
                ]
            ),
        ),
    }


def obter_permissoes_historico_cliente_admin(
    contexto_usuario: dict,
) -> set[str]:
    return {
        str(permissao).strip()
        for permissao
        in (
            contexto_usuario.get("permissoes")
            or []
        )
        if str(permissao).strip()
    }


def pode_ver_historico_cliente_admin(
    contexto_usuario: dict,
) -> bool:
    papel = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = (
        obter_permissoes_historico_cliente_admin(
            contexto_usuario
        )
    )

    return (
        papel == "gestor"
        or "*" in permissoes
        or "ver_clientes" in permissoes
        or "gerenciar_clientes" in permissoes
        or "editar_cliente" in permissoes
        or (
            papel == "prestador"
            and (
                "ver_clientes_dos_proprios_atendimentos"
                in permissoes
            )
        )
    )


def pode_ver_financeiro_historico_cliente_admin(
    contexto_usuario: dict,
) -> bool:
    papel = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = (
        obter_permissoes_historico_cliente_admin(
            contexto_usuario
        )
    )

    if (
        papel == "gestor"
        or "*" in permissoes
        or "ver_financeiro_geral"
        in permissoes
    ):
        return True

    return (
        papel == "prestador"
        and (
            "ver_financeiro_proprio"
            in permissoes
            or "ver_comissao_propria"
            in permissoes
        )
    )


def normalizar_telefone_cliente(telefone: str) -> str:
    return "".join(
        caractere
        for caractere in str(telefone or "")
        if caractere.isdigit()
    )


@router.get("/api/{tenant_slug}/admin/clientes/historico")
def obter_historico_cliente_admin(
    tenant_slug: str,
    telefone: str = Query(...),
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    if not pode_ver_historico_cliente_admin(
        contexto_usuario
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao "
                "para visualizar clientes."
            ),
        )

    papel_operacional = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    profissional_vinculado = str(
        contexto_usuario.get(
            "profissional_nome"
        )
        or ""
    ).strip()

    pode_ver_valores = (
        pode_ver_financeiro_historico_cliente_admin(
            contexto_usuario
        )
    )

    telefone_normalizado = normalizar_telefone_cliente(
        telefone
    )

    if not telefone_normalizado:
        raise HTTPException(
            status_code=422,
            detail="Telefone inválido.",
        )

    agendamentos = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug == tenant_slug,
        )
        .order_by(
            models.Agendamento.data.desc(),
            models.Agendamento.horario.desc(),
        )
        .all()
    )

    historico = [
        agendamento
        for agendamento in agendamentos
        if (
            normalizar_telefone_cliente(
                agendamento.telefone_cliente
            )
            == telefone_normalizado
        )
        and (
            papel_operacional != "prestador"
            or (
                profissional_vinculado
                and agendamento.profissional
                == profissional_vinculado
            )
        )
    ]

    faturamento_total = sum(
        float(agendamento.valor or 0)
        for agendamento in historico
        if (agendamento.status or "confirmado") == "concluido"
    )

    cancelamentos = [
        agendamento
        for agendamento in historico
        if (agendamento.status or "") == "cancelado"
    ]

    return {
        "telefone": telefone_normalizado,
        "total_agendamentos": len(historico),
        "total_cancelamentos": len(cancelamentos),
        "faturamento_total_concluido": (
            faturamento_total
            if pode_ver_valores
            else None
        ),
        "agendamentos": [
            serializar_agendamento_admin(
                agendamento,
                incluir_valor=pode_ver_valores,
            )
            for agendamento in historico
        ],
    }


# ==========================================
# AVALIACOES - RECUPERACAO ADMIN
# ==========================================

STATUS_RECUPERACAO_AVALIACAO = {
    "pendente",
    "em_contato",
    "recuperado",
    "nao_recuperado",
}

STATUS_RECUPERACAO_CONCLUIDOS = {
    "recuperado",
    "nao_recuperado",
}


def validar_acesso_recuperacao_avaliacao_admin(
    contexto_usuario: dict,
) -> None:
    papel_operacional = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = (
        contexto_usuario.get("permissoes")
        or []
    )

    acesso_total = (
        papel_operacional == "gestor"
        or "*" in permissoes
    )

    if not acesso_total:
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "gerenciar recuperacoes "
                "de satisfacao."
            ),
        )


def serializar_recuperacao_avaliacao_admin(
    recuperacao: models.RecuperacaoAvaliacao,
) -> dict:
    return {
        "id": recuperacao.id,
        "avaliacao_id":
            recuperacao.avaliacao_id,
        "status": recuperacao.status,
        "iniciado_em": (
            recuperacao.iniciado_em.isoformat()
            if recuperacao.iniciado_em
            else None
        ),
        "concluido_em": (
            recuperacao.concluido_em.isoformat()
            if recuperacao.concluido_em
            else None
        ),
        "criado_em": (
            recuperacao.criado_em.isoformat()
            if recuperacao.criado_em
            else None
        ),
        "atualizado_em": (
            recuperacao.atualizado_em.isoformat()
            if recuperacao.atualizado_em
            else None
        ),
    }



def obter_retorno_pos_recuperacao_admin(
    recuperacao: models.RecuperacaoAvaliacao | None,
    telefone_cliente: str,
    agendamento_origem_id: int,
    agendamentos_tenant: list,
) -> dict | None:
    if (
        not recuperacao
        or not recuperacao.iniciado_em
    ):
        return None

    telefone_normalizado = (
        normalizar_telefone_cliente(
            telefone_cliente
        )
    )

    if not telefone_normalizado:
        return {
            "codigo": "aguardando",
            "rotulo": "Aguardando retorno",
            "agendamento_id": None,
            "criado_em": None,
        }

    posteriores = []

    for agendamento in agendamentos_tenant:
        if agendamento.id == agendamento_origem_id:
            continue

        if (
            normalizar_telefone_cliente(
                agendamento.telefone_cliente
            )
            != telefone_normalizado
        ):
            continue

        if not agendamento.criado_em:
            continue

        if (
            agendamento.criado_em
            <= recuperacao.iniciado_em
        ):
            continue

        posteriores.append(agendamento)

    concluidos = [
        agendamento
        for agendamento in posteriores
        if str(
            agendamento.status or ""
        ).strip().lower() == "concluido"
    ]

    if concluidos:
        agendamento = max(
            concluidos,
            key=lambda item: (
                item.criado_em,
                item.id,
            ),
        )

        return {
            "codigo": "concluido",
            "rotulo":
                "Conclusao posterior observada",
            "agendamento_id": agendamento.id,
            "criado_em": (
                agendamento.criado_em.isoformat()
                if agendamento.criado_em
                else None
            ),
        }

    ativos = [
        agendamento
        for agendamento in posteriores
        if str(
            agendamento.status or ""
        ).strip().lower()
        not in {
            "cancelado",
            "faltou",
        }
    ]

    if ativos:
        agendamento = max(
            ativos,
            key=lambda item: (
                item.criado_em,
                item.id,
            ),
        )

        return {
            "codigo": "agendado",
            "rotulo":
                "Novo agendamento observado",
            "agendamento_id": agendamento.id,
            "criado_em": (
                agendamento.criado_em.isoformat()
                if agendamento.criado_em
                else None
            ),
        }

    return {
        "codigo": "aguardando",
        "rotulo": "Aguardando retorno",
        "agendamento_id": None,
        "criado_em": None,
    }

def obter_avaliacao_para_recuperacao_admin(
    db: Session,
    tenant_slug: str,
    avaliacao_id: int,
) -> models.AvaliacaoAtendimento:
    avaliacao = (
        db.query(models.AvaliacaoAtendimento)
        .filter(
            models.AvaliacaoAtendimento.id
            == avaliacao_id,
            models.AvaliacaoAtendimento.barbearia_slug
            == tenant_slug,
        )
        .first()
    )

    if not avaliacao:
        raise HTTPException(
            status_code=404,
            detail="Avaliacao nao encontrada.",
        )

    return avaliacao


@router.post(
    "/api/{tenant_slug}/admin/avaliacoes/"
    "{avaliacao_id}/recuperacao",
    status_code=201,
)
def iniciar_recuperacao_avaliacao_admin(
    tenant_slug: str,
    avaliacao_id: int,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_recuperacao_avaliacao_admin(
        contexto_usuario
    )

    avaliacao = (
        obter_avaliacao_para_recuperacao_admin(
            db,
            tenant_slug,
            avaliacao_id,
        )
    )

    if int(avaliacao.nota or 0) not in (1, 2):
        raise HTTPException(
            status_code=422,
            detail=(
                "Somente avaliacoes com nota "
                "1 ou 2 podem iniciar recuperacao."
            ),
        )

    recuperacao = (
        db.query(models.RecuperacaoAvaliacao)
        .filter(
            models.RecuperacaoAvaliacao.barbearia_slug
            == tenant_slug,
            models.RecuperacaoAvaliacao.avaliacao_id
            == avaliacao.id,
        )
        .first()
    )

    agora = datetime.now(UTC).replace(tzinfo=None)

    if recuperacao:
        status_atual = str(
            recuperacao.status or ""
        ).strip().lower()

        if status_atual in (
            STATUS_RECUPERACAO_CONCLUIDOS
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Esta recuperacao ja foi "
                    "encerrada."
                ),
            )

        if status_atual == "pendente":
            recuperacao.status = "em_contato"

        if recuperacao.iniciado_em is None:
            recuperacao.iniciado_em = agora

    else:
        recuperacao = models.RecuperacaoAvaliacao(
            barbearia_slug=tenant_slug,
            avaliacao_id=avaliacao.id,
            status="em_contato",
            iniciado_em=agora,
        )

        db.add(recuperacao)

    try:
        db.commit()
        db.refresh(recuperacao)

    except IntegrityError:
        db.rollback()

        recuperacao_concorrente = (
            db.query(models.RecuperacaoAvaliacao)
            .filter(
                models.RecuperacaoAvaliacao.barbearia_slug
                == tenant_slug,
                models.RecuperacaoAvaliacao.avaliacao_id
                == avaliacao.id,
            )
            .first()
        )

        if not recuperacao_concorrente:
            raise

        status_concorrente = str(
            recuperacao_concorrente.status or ""
        ).strip().lower()

        if status_concorrente in (
            STATUS_RECUPERACAO_CONCLUIDOS
        ):
            raise HTTPException(
                status_code=409,
                detail=(
                    "Esta recuperacao ja foi "
                    "encerrada."
                ),
            )

        recuperacao = recuperacao_concorrente

    except Exception:
        db.rollback()
        raise

    return {
        "mensagem":
            "Recuperacao iniciada com sucesso.",
        "recuperacao":
            serializar_recuperacao_avaliacao_admin(
                recuperacao
            ),
    }


@router.get(
    "/api/{tenant_slug}/admin/avaliacoes/"
    "{avaliacao_id}/recuperacao"
)
def obter_recuperacao_avaliacao_admin(
    tenant_slug: str,
    avaliacao_id: int,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_recuperacao_avaliacao_admin(
        contexto_usuario
    )

    obter_avaliacao_para_recuperacao_admin(
        db,
        tenant_slug,
        avaliacao_id,
    )

    recuperacao = (
        db.query(models.RecuperacaoAvaliacao)
        .filter(
            models.RecuperacaoAvaliacao.barbearia_slug
            == tenant_slug,
            models.RecuperacaoAvaliacao.avaliacao_id
            == avaliacao_id,
        )
        .first()
    )

    if not recuperacao:
        raise HTTPException(
            status_code=404,
            detail=(
                "Recuperacao ainda nao iniciada."
            ),
        )

    return {
        "recuperacao":
            serializar_recuperacao_avaliacao_admin(
                recuperacao
            ),
    }


@router.put(
    "/api/{tenant_slug}/admin/avaliacoes/"
    "{avaliacao_id}/recuperacao/status"
)
def atualizar_status_recuperacao_avaliacao_admin(
    tenant_slug: str,
    avaliacao_id: int,
    dados: AtualizarStatusRecuperacaoAvaliacao,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    validar_acesso_recuperacao_avaliacao_admin(
        contexto_usuario
    )

    novo_status = str(
        dados.status or ""
    ).strip().lower()

    status_atualizaveis = {
        "em_contato",
        "recuperado",
        "nao_recuperado",
    }

    if novo_status not in status_atualizaveis:
        raise HTTPException(
            status_code=422,
            detail=(
                "Status de recuperacao invalido."
            ),
        )

    obter_avaliacao_para_recuperacao_admin(
        db,
        tenant_slug,
        avaliacao_id,
    )

    recuperacao = (
        db.query(models.RecuperacaoAvaliacao)
        .filter(
            models.RecuperacaoAvaliacao.barbearia_slug
            == tenant_slug,
            models.RecuperacaoAvaliacao.avaliacao_id
            == avaliacao_id,
        )
        .first()
    )

    if not recuperacao:
        raise HTTPException(
            status_code=404,
            detail=(
                "Recuperacao ainda nao iniciada."
            ),
        )

    status_atual = str(
        recuperacao.status or ""
    ).strip().lower()

    if (
        status_atual
        in STATUS_RECUPERACAO_CONCLUIDOS
    ):
        if novo_status == status_atual:
            return {
                "mensagem":
                    "Status de recuperacao mantido.",
                "recuperacao":
                    serializar_recuperacao_avaliacao_admin(
                        recuperacao
                    ),
            }

        raise HTTPException(
            status_code=409,
            detail=(
                "Uma recuperacao encerrada "
                "nao pode mudar de resultado."
            ),
        )

    if (
        status_atual == "pendente"
        and novo_status
        in STATUS_RECUPERACAO_CONCLUIDOS
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Inicie o contato antes de "
                "encerrar a recuperacao."
            ),
        )

    agora = datetime.now(UTC).replace(tzinfo=None)

    if novo_status == "em_contato":
        recuperacao.status = "em_contato"

        if recuperacao.iniciado_em is None:
            recuperacao.iniciado_em = agora

        recuperacao.concluido_em = None

    else:
        recuperacao.status = novo_status

        if recuperacao.iniciado_em is None:
            recuperacao.iniciado_em = agora

        recuperacao.concluido_em = agora

    try:
        db.commit()
        db.refresh(recuperacao)
    except Exception:
        db.rollback()
        raise

    return {
        "mensagem":
            "Status de recuperacao atualizado.",
        "recuperacao":
            serializar_recuperacao_avaliacao_admin(
                recuperacao
            ),
    }


# ==========================================
# AVALIACOES - RESUMO ADMIN
# ==========================================

@router.get(
    "/api/{tenant_slug}/admin/avaliacoes/resumo"
)
def obter_resumo_avaliacoes_admin(
    tenant_slug: str,
    db: Session = Depends(get_db),
    _tenant_autorizado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    papel_operacional = str(
        contexto_usuario.get("papel")
        or ""
    ).strip().lower()

    permissoes = (
        contexto_usuario.get("permissoes")
        or []
    )

    acesso_total = (
        papel_operacional == "gestor"
        or "*" in permissoes
    )

    if not acesso_total:
        raise HTTPException(
            status_code=403,
            detail=(
                "Usuario sem permissao para "
                "visualizar o resumo de satisfacao."
            ),
        )

    avaliacoes = (
        db.query(models.AvaliacaoAtendimento)
        .filter(
            models.AvaliacaoAtendimento.barbearia_slug
            == tenant_slug
        )
        .order_by(
            models.AvaliacaoAtendimento.criado_em.desc(),
            models.AvaliacaoAtendimento.id.desc(),
        )
        .all()
    )

    total = len(avaliacoes)

    soma_notas = sum(
        int(avaliacao.nota or 0)
        for avaliacao in avaliacoes
    )

    media = (
        round(soma_notas / total, 2)
        if total
        else 0
    )

    distribuicao = {
        str(nota): 0
        for nota in range(1, 6)
    }

    for avaliacao in avaliacoes:
        nota = int(avaliacao.nota or 0)

        if 1 <= nota <= 5:
            distribuicao[str(nota)] += 1

    comentarios_recentes = []

    for avaliacao in avaliacoes:
        comentario = str(
            avaliacao.comentario or ""
        ).strip()

        if not comentario:
            continue

        comentarios_recentes.append(
            {
                "id": avaliacao.id,
                "agendamento_id":
                    avaliacao.agendamento_id,
                "nota": avaliacao.nota,
                "comentario": comentario,
                "criado_em": (
                    avaliacao.criado_em.isoformat()
                    if avaliacao.criado_em
                    else None
                ),
            }
        )

        if len(comentarios_recentes) >= 5:
            break

    ids_agendamentos_insatisfeitos = [
        avaliacao.agendamento_id
        for avaliacao in avaliacoes
        if int(avaliacao.nota or 0) in (1, 2)
    ]

    agendamentos_por_id = {}

    if ids_agendamentos_insatisfeitos:
        agendamentos_insatisfeitos = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.barbearia_slug
                == tenant_slug,
                models.Agendamento.id.in_(
                    ids_agendamentos_insatisfeitos
                ),
            )
            .all()
        )

        agendamentos_por_id = {
            agendamento.id: agendamento
            for agendamento
            in agendamentos_insatisfeitos
        }

    ids_avaliacoes_insatisfeitas = [
        avaliacao.id
        for avaliacao in avaliacoes
        if int(avaliacao.nota or 0) in (1, 2)
    ]

    recuperacoes_por_avaliacao = {}

    if ids_avaliacoes_insatisfeitas:
        recuperacoes = (
            db.query(models.RecuperacaoAvaliacao)
            .filter(
                models.RecuperacaoAvaliacao.barbearia_slug
                == tenant_slug,
                models.RecuperacaoAvaliacao.avaliacao_id.in_(
                    ids_avaliacoes_insatisfeitas
                ),
            )
            .all()
        )

        recuperacoes_por_avaliacao = {
            recuperacao.avaliacao_id: recuperacao
            for recuperacao in recuperacoes
        }

    retornos_pos_recuperacao_por_avaliacao = {}

    agendamentos_tenant_retorno = []

    if recuperacoes_por_avaliacao:
        agendamentos_tenant_retorno = (
            db.query(models.Agendamento)
            .filter(
                models.Agendamento.barbearia_slug
                == tenant_slug
            )
            .all()
        )

        for avaliacao in avaliacoes:
            recuperacao = (
                recuperacoes_por_avaliacao.get(
                    avaliacao.id
                )
            )

            if not recuperacao:
                continue

            agendamento_origem = (
                agendamentos_por_id.get(
                    avaliacao.agendamento_id
                )
            )

            if not agendamento_origem:
                continue

            retorno = (
                obter_retorno_pos_recuperacao_admin(
                    recuperacao,
                    agendamento_origem.telefone_cliente,
                    agendamento_origem.id,
                    agendamentos_tenant_retorno,
                )
            )

            if retorno:
                retornos_pos_recuperacao_por_avaliacao[
                    avaliacao.id
                ] = retorno

    retornos_acompanhados = list(
        retornos_pos_recuperacao_por_avaliacao.values()
    )

    total_retorno_aguardando = sum(
        1
        for retorno in retornos_acompanhados
        if retorno.get("codigo") == "aguardando"
    )

    total_retorno_agendado = sum(
        1
        for retorno in retornos_acompanhados
        if retorno.get("codigo") == "agendado"
    )

    total_retorno_concluido = sum(
        1
        for retorno in retornos_acompanhados
        if retorno.get("codigo") == "concluido"
    )

    total_retorno_com_sinal = (
        total_retorno_agendado
        + total_retorno_concluido
    )

    total_retorno_acompanhado = len(
        retornos_acompanhados
    )

    taxa_sinal_retorno = (
        round(
            (
                total_retorno_com_sinal
                / total_retorno_acompanhado
            )
            * 100,
            1,
        )
        if total_retorno_acompanhado
        else 0.0
    )

    metricas_retorno_recuperacao = {
        "acompanhadas":
            total_retorno_acompanhado,
        "aguardando":
            total_retorno_aguardando,
        "novo_agendamento":
            total_retorno_agendado,
        "conclusao_posterior":
            total_retorno_concluido,
        "sinal_retorno":
            total_retorno_com_sinal,
        "taxa_sinal_retorno":
            taxa_sinal_retorno,
    }

    recuperacoes_registradas = list(
        recuperacoes_por_avaliacao.values()
    )

    total_em_contato = sum(
        1
        for recuperacao in recuperacoes_registradas
        if str(
            recuperacao.status or ""
        ).strip().lower() == "em_contato"
    )

    total_recuperados = sum(
        1
        for recuperacao in recuperacoes_registradas
        if str(
            recuperacao.status or ""
        ).strip().lower() == "recuperado"
    )

    total_nao_recuperados = sum(
        1
        for recuperacao in recuperacoes_registradas
        if str(
            recuperacao.status or ""
        ).strip().lower() == "nao_recuperado"
    )

    total_encerrados = (
        total_recuperados
        + total_nao_recuperados
    )

    taxa_recuperacao = (
        round(
            (
                total_recuperados
                / total_encerrados
            )
            * 100,
            1,
        )
        if total_encerrados
        else 0.0
    )

    metricas_recuperacao = {
        "em_contato": total_em_contato,
        "recuperados": total_recuperados,
        "nao_recuperados": total_nao_recuperados,
        "encerrados": total_encerrados,
        "taxa_recuperacao": taxa_recuperacao,
    }

    recuperacoes_prioritarias = []

    for avaliacao in avaliacoes:
        nota = int(avaliacao.nota or 0)

        if nota not in (1, 2):
            continue

        agendamento = agendamentos_por_id.get(
            avaliacao.agendamento_id
        )

        if not agendamento:
            continue

        recuperacoes_prioritarias.append(
            {
                "avaliacao_id": avaliacao.id,
                "agendamento_id":
                    avaliacao.agendamento_id,
                "nota": nota,
                "comentario":
                    avaliacao.comentario,
                "cliente_nome":
                    agendamento.cliente_nome,
                "telefone_cliente":
                    normalizar_telefone_cliente(
                        agendamento.telefone_cliente
                    ),
                "criado_em": (
                    avaliacao.criado_em.isoformat()
                    if avaliacao.criado_em
                    else None
                ),
                "retorno_pos_recuperacao":
                    retornos_pos_recuperacao_por_avaliacao.get(
                        avaliacao.id
                    ),
                "recuperacao": (
                    serializar_recuperacao_avaliacao_admin(
                        recuperacoes_por_avaliacao.get(
                            avaliacao.id
                        )
                    )
                    if recuperacoes_por_avaliacao.get(
                        avaliacao.id
                    )
                    else None
                ),
            }
        )

        if len(recuperacoes_prioritarias) >= 10:
            break

    return {
        "total_avaliacoes": total,
        "nota_media": media,
        "distribuicao": distribuicao,
        "comentarios_recentes":
            comentarios_recentes,
        "recuperacoes_prioritarias":
            recuperacoes_prioritarias,
        "metricas_recuperacao":
            metricas_recuperacao,
        "metricas_retorno_recuperacao":
            metricas_retorno_recuperacao,
    }


@router.get("/api/{tenant_slug}/agendamentos/publico")
def listar_agendamentos_cliente_publico(
    tenant_slug: str,
    telefone: str = Query(...),
    db: Session = Depends(get_db),
    autorizacao_cliente: str | None = Header(
        default=None,
        alias="Authorization",
    ),
):



    telefone_normalizado = normalizar_telefone_cliente(telefone)

    if not telefone_normalizado:
        raise HTTPException(
            status_code=422,
            detail="Telefone inválido.",
        )

    from datetime import datetime, timezone
    from settings import get_settings
    from services.cliente_verificacao_service import (
        validar_sessao_verificada_cliente,
    )

    credencial = (autorizacao_cliente or "").strip()
    partes = credencial.split()

    if (
        len(partes) != 2
        or partes[0].lower() != "bearer"
        or not partes[1]
    ):
        raise HTTPException(
            status_code=401,
            detail="Verificacao do cliente necessaria.",
        )

    chave_secreta = get_settings().cliente_otp_secret_key

    if not chave_secreta:
        raise HTTPException(
            status_code=503,
            detail="Autenticacao indisponivel.",
        )

    sessao_valida = validar_sessao_verificada_cliente(
        db=db,
        tenant_slug=tenant_slug,
        telefone=telefone_normalizado,
        token=partes[1],
        chave_secreta=chave_secreta,
        agora=datetime.now(timezone.utc).replace(tzinfo=None),
    )

    if not sessao_valida:
        raise HTTPException(
            status_code=401,
            detail="Sessao do cliente invalida ou expirada.",
        )

    limite_cancelamento_horas = obter_configuracao_cancelamento(
        db,
        tenant_slug,
    )

    agendamentos = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug == tenant_slug,
        )
        .order_by(
            models.Agendamento.data.desc(),
            models.Agendamento.horario.desc(),
        )
        .all()
    )

    agendamentos_cliente = [
        agendamento
        for agendamento in agendamentos
        if normalizar_telefone_cliente(
            agendamento.telefone_cliente
        ) == telefone_normalizado
    ]

    ids_agendamentos = [
        agendamento.id
        for agendamento in agendamentos_cliente
    ]

    avaliacoes = []

    if ids_agendamentos:
        avaliacoes = (
            db.query(models.AvaliacaoAtendimento)
            .filter(
                models.AvaliacaoAtendimento.barbearia_slug
                == tenant_slug,

                models.AvaliacaoAtendimento.agendamento_id.in_(
                    ids_agendamentos
                ),
            )
            .all()
        )

    avaliacoes_por_agendamento = {
        avaliacao.agendamento_id: avaliacao
        for avaliacao in avaliacoes
    }

    return {
        "telefone": telefone_normalizado,
        "limite_cancelamento_horas": limite_cancelamento_horas,
        "total": len(agendamentos_cliente),
        "agendamentos": [
            {
                **serializar_agendamento_publico(agendamento),
                **calcular_permissao_cancelamento_cliente(
                    agendamento,
                    limite_cancelamento_horas,
                ),
                **calcular_permissao_reagendamento_cliente(
                    agendamento,
                    limite_cancelamento_horas,
                ),

                "avaliacao":
                    serializar_avaliacao_atendimento_publica(
                        avaliacoes_por_agendamento.get(
                            agendamento.id
                        )
                    ),

                "pode_avaliar": (
                    (agendamento.status or "confirmado")
                    == "concluido"
                    and agendamento.id
                    not in avaliacoes_por_agendamento
                ),
            }
            for agendamento in agendamentos_cliente
        ],
    }


@router.get("/api/{tenant_slug}/agendamentos/publico/{codigo_publico}")
def obter_agendamento_cliente_publico(
    tenant_slug: str,
    codigo_publico: str,
    db: Session = Depends(get_db),
    autorizacao_cliente: str | None = Header(
        default=None,
        alias="Authorization",
    ),
):
    configuracao = get_settings()
    chave_acesso = (
        configuracao.cliente_acesso_individual_secret_key
    )

    if not isinstance(chave_acesso, str) or not chave_acesso.strip():
        raise HTTPException(
            status_code=503,
            detail="Consulta individual temporariamente indisponivel.",
        )

    from services.acesso_individual_cliente_service import (
        validar_credencial_acesso_individual,
    )

    partes = (autorizacao_cliente or "").strip().split()

    if (
        len(partes) != 2
        or partes[0].lower() != "bearer"
        or not validar_credencial_acesso_individual(
            credencial=partes[1],
            tenant_slug=tenant_slug,
            codigo_publico=codigo_publico,
            chave_secreta=chave_acesso,
        )
    ):
        raise HTTPException(
            status_code=403,
            detail="Acesso individual nao autorizado.",
        )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug == tenant_slug,
            models.Agendamento.codigo_publico == codigo_publico,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento não encontrado.",
        )

    limite_cancelamento_horas = obter_configuracao_cancelamento(
        db,
        tenant_slug,
    )

    return {
        "limite_cancelamento_horas": limite_cancelamento_horas,
        "agendamento": {
            **serializar_agendamento_publico(agendamento),
            **calcular_permissao_cancelamento_cliente(
                agendamento,
                limite_cancelamento_horas,
            ),
            **calcular_permissao_reagendamento_cliente(
                agendamento,
                limite_cancelamento_horas,
            ),
        },
    }


@router.get(
    "/api/{tenant_slug}/agendamentos/publico/"
    "{codigo_publico}/horarios-reagendamento"
)
def listar_horarios_reagendamento_cliente_publico(
    tenant_slug: str,
    codigo_publico: str,
    telefone: str = Query(...),
    data: str = Query(...),
    db: Session = Depends(get_db),
):
    empresa = (
        db.query(
            models.Barbearia
        )
        .filter(
            models.Barbearia.slug
            == tenant_slug
        )
        .first()
    )

    if not empresa:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado.",
        )

    validar_empresa_pode_operar(
        db=db,
        empresa=empresa,
    )

    telefone_normalizado = (
        normalizar_telefone_cliente(
            telefone
        )
    )

    if not telefone_normalizado:
        raise HTTPException(
            status_code=422,
            detail="Telefone invalido.",
        )

    agendamento = (
        db.query(
            models.Agendamento
        )
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug,

            models.Agendamento.codigo_publico
            == codigo_publico,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        )

    telefone_agendamento = (
        normalizar_telefone_cliente(
            agendamento.telefone_cliente
        )
    )

    if (
        telefone_agendamento
        != telefone_normalizado
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Telefone nao corresponde "
                "ao agendamento."
            ),
        )

    limite_horas = (
        obter_configuracao_cancelamento(
            db,
            tenant_slug,
        )
    )

    permissao = (
        calcular_permissao_reagendamento_cliente(
            agendamento,
            limite_horas,
        )
    )

    if not permissao["pode_reagendar"]:
        raise HTTPException(
            status_code=403,
            detail=(
                permissao[
                    "motivo_reagendamento"
                ]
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

    resultado = (
        agendamento_service
        .obter_horarios_disponiveis(
            db=db,
            tenant_slug=tenant_slug,
            data_agendamento=data,
            duracao_minutos=servico.duracao,
            profissional_nome=
                agendamento.profissional,
            agendamento_id_ignorar=
                agendamento.id,
        )
    )

    return {
        "codigo_publico":
            agendamento.codigo_publico,

        "servico":
            agendamento.servico,

        "profissional":
            agendamento.profissional,

        "data":
            data,

        "horarios_disponiveis":
            resultado[
                "horarios_disponiveis"
            ],
    }


@router.put(
    "/api/{tenant_slug}/agendamentos/publico/"
    "{codigo_publico}/reagendar"
)
def reagendar_agendamento_cliente_publico(
    tenant_slug: str,
    codigo_publico: str,
    dados: ReagendarAgendamentoCliente,
    db: Session = Depends(get_db),
    autorizacao_cliente: str | None = Header(
        default=None,
        alias="Authorization",
    ),
):
    empresa = (
        db.query(
            models.Barbearia
        )
        .filter(
            models.Barbearia.slug
            == tenant_slug
        )
        .first()
    )

    if not empresa:
        raise HTTPException(
            status_code=404,
            detail="Estabelecimento nao encontrado.",
        )

    validar_empresa_pode_operar(
        db=db,
        empresa=empresa,
    )

    telefone_normalizado = (
        normalizar_telefone_cliente(
            dados.telefone_cliente
        )
    )

    if not telefone_normalizado:
        raise HTTPException(
            status_code=422,
            detail="Telefone invalido.",
        )

    from services.cliente_otp_autorizacao_http import (
        exigir_sessao_otp_cliente,
    )

    exigir_sessao_otp_cliente(
        db=db,
        tenant_slug=tenant_slug,
        telefone=telefone_normalizado,
        autorizacao=autorizacao_cliente,
    )

    agendamento = (
        db.query(
            models.Agendamento
        )
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug,

            models.Agendamento.codigo_publico
            == codigo_publico,
        )
        .with_for_update()
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        )

    telefone_agendamento = (
        normalizar_telefone_cliente(
            agendamento.telefone_cliente
        )
    )

    if (
        telefone_agendamento
        != telefone_normalizado
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Telefone nao corresponde "
                "ao agendamento."
            ),
        )

    limite_horas = (
        obter_configuracao_cancelamento(
            db,
            tenant_slug,
        )
    )

    permissao = (
        calcular_permissao_reagendamento_cliente(
            agendamento,
            limite_horas,
        )
    )

    if not permissao["pode_reagendar"]:
        raise HTTPException(
            status_code=403,
            detail=(
                permissao[
                    "motivo_reagendamento"
                ]
            ),
        )

    data_anterior = agendamento.data
    horario_anterior = str(
        agendamento.horario
        or ""
    )

    agendamento = (
        agendamento_service
        .reagendar_agendamento_existente(
            db=db,
            tenant_slug=tenant_slug,
            agendamento=agendamento,
            nova_data=dados.data,
            novo_horario=dados.horario,
            commit=False,
        )
    )

    data_nova = (
        agendamento.data.isoformat()
        if hasattr(
            agendamento.data,
            "isoformat",
        )
        else str(
            agendamento.data
        )
    )

    horario_novo = str(
        agendamento.horario
        or ""
    )

    data_anterior_chave = (
        data_anterior.isoformat()
        if hasattr(
            data_anterior,
            "isoformat",
        )
        else str(
            data_anterior
        )
    )

    payload_push = (
        push_notification_service
        .montar_payload_reagendamento_agendamento_admin(
            agendamento=agendamento,
            data_anterior=data_anterior,
            horario_anterior=horario_anterior,
        )
    )

    chave_idempotencia = (
        f"reagendamento:{agendamento.id}:"
        f"{data_anterior_chave}:{horario_anterior}:"
        f"{data_nova}:{horario_novo}"
    )

    push_outbox_service.criar_ou_obter_evento_outbox(
        db,
        barbearia_slug=tenant_slug,
        chave_idempotencia=chave_idempotencia,
        evento="reagendamento_agendamento",
        agendamento_id=agendamento.id,
        payload=payload_push,
        commit=False,
    )

    db.commit()
    db.refresh(
        agendamento
    )

    return {
        "mensagem":
            "Agendamento reagendado com sucesso.",

        "agendamento": {
            **serializar_agendamento_publico(
                agendamento
            ),
            **calcular_permissao_cancelamento_cliente(
                agendamento,
                limite_horas,
            ),
            **calcular_permissao_reagendamento_cliente(
                agendamento,
                limite_horas,
            ),
        },
    }


@router.put(
    "/api/{tenant_slug}/agendamentos/publico/"
    "{codigo_publico}/confirmar-presenca"
)
def confirmar_presenca_cliente_publico(
    tenant_slug: str,
    codigo_publico: str,
    dados: ConfirmarPresencaCliente,
    db: Session = Depends(get_db),
):
    telefone_normalizado = (
        normalizar_telefone_cliente(
            dados.telefone_cliente
        )
    )

    if not telefone_normalizado:
        raise HTTPException(
            status_code=422,
            detail="Telefone invalido.",
        )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug,
            models.Agendamento.codigo_publico
            == codigo_publico,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        )

    telefone_agendamento = (
        normalizar_telefone_cliente(
            agendamento.telefone_cliente
        )
    )

    if (
        telefone_agendamento
        != telefone_normalizado
    ):
        raise HTTPException(
            status_code=403,
            detail=(
                "Telefone nao corresponde "
                "ao agendamento."
            ),
        )

    status = str(
        agendamento.status
        or "confirmado"
    ).strip().lower()

    if status == "cancelado":
        raise HTTPException(
            status_code=403,
            detail=(
                "Agendamento cancelado nao pode "
                "ter presenca confirmada."
            ),
        )

    if status in {
        "concluido",
        "faltou",
    }:
        raise HTTPException(
            status_code=403,
            detail=(
                "Este agendamento nao pode mais "
                "ter presenca confirmada."
            ),
        )

    data_hora_agendada = (
        obter_data_hora_agendamento(
            agendamento
        )
    )

    agora = datetime.now()

    if agora >= data_hora_agendada:
        raise HTTPException(
            status_code=403,
            detail=(
                "Este agendamento ja passou."
            ),
        )

    if agendamento.confirmado_cliente_em:
        return {
            "mensagem": (
                "Presenca ja estava confirmada."
            ),
            "agendamento": (
                serializar_agendamento_publico(
                    agendamento
                )
            ),
        }

    agendamento.confirmado_cliente_em = (
        datetime.now(UTC).replace(
            tzinfo=None
        )
    )

    agendamento.confirmacao_cliente_origem = (
        "publico"
    )

    payload_push = (
        push_notification_service
        .montar_payload_confirmacao_presenca_admin(
            agendamento
        )
    )

    push_outbox_service.criar_ou_obter_evento_outbox(
        db,
        barbearia_slug=tenant_slug,
        chave_idempotencia=(
            "confirmacao-presenca:"
            f"{agendamento.id}"
        ),
        evento="confirmacao_presenca",
        agendamento_id=agendamento.id,
        payload=payload_push,
        commit=False,
    )

    db.commit()
    db.refresh(
        agendamento
    )

    return {
        "mensagem": (
            "Presenca confirmada com sucesso."
        ),
        "agendamento": (
            serializar_agendamento_publico(
                agendamento
            )
        ),
    }


@router.put("/api/{tenant_slug}/agendamentos/publico/{codigo_publico}/cancelar")
def cancelar_agendamento_cliente_publico(
    tenant_slug: str,
    codigo_publico: str,
    dados: CancelarAgendamentoCliente,
    db: Session = Depends(get_db),
    autorizacao_cliente: str | None = Header(
        default=None,
        alias="Authorization",
    ),
):
    telefone_normalizado = normalizar_telefone_cliente(
        dados.telefone_cliente
    )

    if not telefone_normalizado:
        raise HTTPException(
            status_code=422,
            detail="Telefone inválido.",
        )

    from services.cliente_otp_autorizacao_http import (
        exigir_sessao_otp_cliente,
    )

    exigir_sessao_otp_cliente(
        db=db,
        tenant_slug=tenant_slug,
        telefone=telefone_normalizado,
        autorizacao=autorizacao_cliente,
    )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug == tenant_slug,
            models.Agendamento.codigo_publico == codigo_publico,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento não encontrado.",
        )

    telefone_agendamento = normalizar_telefone_cliente(
        agendamento.telefone_cliente
    )

    if telefone_agendamento != telefone_normalizado:
        raise HTTPException(
            status_code=403,
            detail="Telefone não corresponde ao agendamento.",
        )

    limite_cancelamento_horas = obter_configuracao_cancelamento(
        db,
        tenant_slug,
    )

    permissao = calcular_permissao_cancelamento_cliente(
        agendamento,
        limite_cancelamento_horas,
    )

    if not permissao["pode_cancelar"]:
        raise HTTPException(
            status_code=403,
            detail=permissao["motivo"],
        )

    motivo = (
        dados.motivo_cancelamento.strip()
        if dados.motivo_cancelamento
        else "Cancelado pelo cliente"
    )

    agendamento.status = "cancelado"
    agendamento.motivo_cancelamento = motivo
    agendamento.cancelado_por = "cliente"
    agendamento.cancelado_em = datetime.now(UTC).replace(tzinfo=None)

    payload_push = (
        push_notification_service
        .montar_payload_cancelamento_agendamento_admin(
            agendamento
        )
    )

    push_outbox_service.criar_ou_obter_evento_outbox(
        db,
        barbearia_slug=tenant_slug,
        chave_idempotencia=(
            "cancelamento-agendamento:"
            f"{agendamento.id}"
        ),
        evento="cancelamento_agendamento",
        agendamento_id=agendamento.id,
        payload=payload_push,
        commit=False,
    )

    db.commit()
    db.refresh(
        agendamento
    )

    return {
        "mensagem": "Agendamento cancelado com sucesso.",
        "agendamento": serializar_agendamento_publico(agendamento),
    }

@router.post(
    "/api/{tenant_slug}/agendamentos/publico/"
    "{codigo_publico}/avaliacao"
)
def criar_avaliacao_atendimento_cliente_publico(
    tenant_slug: str,
    codigo_publico: str,
    dados: CriarAvaliacaoAtendimentoCliente,
    db: Session = Depends(get_db),
):
    telefone_normalizado = normalizar_telefone_cliente(
        dados.telefone_cliente
    )

    if not telefone_normalizado:
        raise HTTPException(
            status_code=422,
            detail="Telefone invalido.",
        )

    if dados.nota < 1 or dados.nota > 5:
        raise HTTPException(
            status_code=422,
            detail="A nota deve estar entre 1 e 5.",
        )

    agendamento = (
        db.query(models.Agendamento)
        .filter(
            models.Agendamento.barbearia_slug
            == tenant_slug,

            models.Agendamento.codigo_publico
            == codigo_publico,

            models.Agendamento.telefone_cliente
            == telefone_normalizado,
        )
        .first()
    )

    if not agendamento:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        )

    if (
        agendamento.status
        or "confirmado"
    ) != "concluido":
        raise HTTPException(
            status_code=403,
            detail=(
                "A avaliacao so pode ser enviada "
                "apos a conclusao do atendimento."
            ),
        )

    existente = (
        db.query(models.AvaliacaoAtendimento)
        .filter(
            models.AvaliacaoAtendimento.barbearia_slug
            == tenant_slug,

            models.AvaliacaoAtendimento.agendamento_id
            == agendamento.id,
        )
        .first()
    )

    if existente:
        raise HTTPException(
            status_code=409,
            detail="Este atendimento ja foi avaliado.",
        )

    comentario = (
        dados.comentario.strip()
        if dados.comentario
        else None
    )

    if comentario == "":
        comentario = None

    if comentario and len(comentario) > 1000:
        raise HTTPException(
            status_code=422,
            detail=(
                "O comentario deve ter no maximo "
                "1000 caracteres."
            ),
        )

    avaliacao = models.AvaliacaoAtendimento(
        barbearia_slug=tenant_slug,
        agendamento_id=agendamento.id,
        nota=dados.nota,
        comentario=comentario,
    )

    db.add(avaliacao)

    try:
        db.commit()
        db.refresh(avaliacao)

    except Exception:
        db.rollback()
        raise

    return {
        "mensagem":
            "Avaliacao registrada com sucesso.",

        "avaliacao": {
            "id":
                avaliacao.id,

            "agendamento_id":
                avaliacao.agendamento_id,

            "nota":
                avaliacao.nota,

            "comentario":
                avaliacao.comentario,

            "criado_em":
                (
                    avaliacao.criado_em.isoformat()
                    if avaliacao.criado_em
                    else None
                ),
        },
    }
