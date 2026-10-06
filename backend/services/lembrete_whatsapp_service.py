from datetime import (
    UTC,
    date,
    datetime,
    time,
    timedelta,
)

from fastapi import HTTPException
from sqlalchemy.orm import Session

import models

from settings import settings

from services import whatsapp_outbox_service


PROVEDOR_WHATSAPP = "meta"

JANELA_ANTECEDENCIA_HORAS = 24
JANELA_TOLERANCIA_MINUTOS = 15


def agora_local_naive() -> datetime:
    return datetime.now(
        UTC
    ).replace(
        tzinfo=None
    )


def converter_horario(
    valor: str,
) -> time:
    horario = str(
        valor or ""
    ).strip()

    try:
        return datetime.strptime(
            horario,
            "%H:%M",
        ).time()

    except ValueError as erro:
        raise HTTPException(
            status_code=422,
            detail="Horario do agendamento invalido.",
        ) from erro


def montar_datetime_agendamento(
    *,
    data_agendamento: date,
    horario: str,
) -> datetime:
    return datetime.combine(
        data_agendamento,
        converter_horario(
            horario
        ),
    )


def dentro_da_janela_24h(
    *,
    momento_agendamento: datetime,
    agora: datetime,
) -> bool:
    alvo = (
        agora
        + timedelta(
            hours=
                JANELA_ANTECEDENCIA_HORAS
        )
    )

    tolerancia = timedelta(
        minutes=
            JANELA_TOLERANCIA_MINUTOS
    )

    inicio = alvo - tolerancia
    fim = alvo + tolerancia

    return (
        inicio
        <= momento_agendamento
        <= fim
    )


def montar_chave_lembrete_24h(
    agendamento: models.Agendamento,
) -> str:
    data_texto = (
        agendamento.data
        .strftime(
            "%Y%m%d"
        )
    )

    horario_texto = str(
        agendamento.horario
        or ""
    ).replace(
        ":",
        "",
    )

    return (
        "lembrete24h:"
        f"agendamento:{agendamento.id}:"
        f"{data_texto}:{horario_texto}"
    )



def montar_url_meus_agendamentos(
    tenant_slug: str,
) -> str:
    base_url = str(
        settings.frontend_base_url
        or settings.frontend_public_url
        or ""
    ).strip().rstrip("/")

    tenant = str(
        tenant_slug or ""
    ).strip()

    if not base_url or not tenant:
        return ""

    return (
        f"{base_url}/"
        "meus-agendamentos.html"
        f"?tenant={tenant}"
    )


def montar_texto_lembrete_24h(
    agendamento: models.Agendamento,
) -> str:
    cliente = str(
        agendamento.cliente_nome
        or ""
    ).strip()

    servico = str(
        agendamento.servico
        or ""
    ).strip()

    profissional = str(
        agendamento.profissional
        or ""
    ).strip()

    data_texto = (
        agendamento.data
        .strftime(
            "%d/%m/%Y"
        )
    )

    horario = str(
        agendamento.horario
        or ""
    ).strip()

    nome_cliente = (
        f", {cliente}"
        if cliente
        else ""
    )

    detalhes_profissional = (
        f" com {profissional}"
        if profissional
        else ""
    )

    url_meus_agendamentos = (
        montar_url_meus_agendamentos(
            agendamento.barbearia_slug
        )
    )

    presenca_confirmada = bool(
        agendamento.confirmado_cliente_em
    )

    if url_meus_agendamentos:
        if presenca_confirmada:
            instrucao_gestao = (
                "Sua presenca ja esta confirmada. "
                "Para ver, reagendar ou cancelar: "
                f"{url_meus_agendamentos}"
            )
        else:
            instrucao_gestao = (
                "Confirme sua presenca e, se precisar, "
                "reagende ou cancele por aqui: "
                f"{url_meus_agendamentos}"
            )
    else:
        if presenca_confirmada:
            instrucao_gestao = (
                "Sua presenca ja esta confirmada. "
                "Se precisar alterar seu horario, "
                "entre em contato com o estabelecimento."
            )
        else:
            instrucao_gestao = (
                "Para confirmar sua presenca ou alterar "
                "seu horario, entre em contato com o "
                "estabelecimento."
            )

    return (
        f"Ola{nome_cliente}! "
        "Este e um lembrete do seu agendamento "
        f"de {servico}{detalhes_profissional} "
        f"em {data_texto} as {horario}. "
        f"{instrucao_gestao}"
    )


def obter_integracao_whatsapp_ativa(
    db: Session,
    *,
    tenant_slug: str,
):
    return (
        db.query(
            models.IntegracaoWhatsAppTenant
        )
        .filter(
            models.IntegracaoWhatsAppTenant
            .barbearia_slug
            == tenant_slug,

            models.IntegracaoWhatsAppTenant
            .ativo
            .is_(True),
        )
        .first()
    )


def tenant_permite_lembretes(
    db: Session,
    *,
    tenant_slug: str,
) -> bool:
    configuracao = (
        db.query(
            models.ConfiguracaoAgenda
        )
        .filter(
            models.ConfiguracaoAgenda
            .barbearia_slug
            == tenant_slug
        )
        .first()
    )

    if configuracao is None:
        return True

    return bool(
        configuracao
        .captar_whatsapp_lembretes
    )


def listar_agendamentos_candidatos(
    db: Session,
    *,
    agora: datetime,
):
    data_inicio = (
        agora.date()
    )

    data_fim = (
        agora
        + timedelta(
            days=2
        )
    ).date()

    return (
        db.query(
            models.Agendamento
        )
        .filter(
            models.Agendamento.status
            == "confirmado",

            models.Agendamento
            .aceita_lembrete_whatsapp
            .is_(True),

            models.Agendamento.data
            >= data_inicio,

            models.Agendamento.data
            <= data_fim,
        )
        .order_by(
            models.Agendamento.data.asc(),
            models.Agendamento.horario.asc(),
            models.Agendamento.id.asc(),
        )
        .all()
    )


def enfileirar_lembretes_24h(
    db: Session,
    *,
    agora: datetime | None = None,
    simular: bool = False,
) -> dict:
    momento_atual = (
        agora
        or agora_local_naive()
    )

    candidatos = (
        listar_agendamentos_candidatos(
            db,
            agora=momento_atual,
        )
    )

    processados = 0
    elegiveis = 0
    enfileirados = 0
    ignorados = 0

    motivos_ignoracao = {}

    erros = []

    def registrar_ignorado(
        motivo: str,
    ):
        nonlocal ignorados

        ignorados += 1

        motivos_ignoracao[
            motivo
        ] = (
            motivos_ignoracao.get(
                motivo,
                0,
            )
            + 1
        )

    for agendamento in candidatos:
        processados += 1

        try:
            momento_agendamento = (
                montar_datetime_agendamento(
                    data_agendamento=
                        agendamento.data,

                    horario=
                        agendamento.horario,
                )
            )

            if not dentro_da_janela_24h(
                momento_agendamento=
                    momento_agendamento,

                agora=
                    momento_atual,
            ):
                registrar_ignorado(
                    "fora_da_janela"
                )

                continue

            tenant_slug = str(
                agendamento.barbearia_slug
                or ""
            ).strip()

            telefone = str(
                agendamento.telefone_cliente
                or ""
            ).strip()

            if not tenant_slug or not telefone:
                registrar_ignorado(
                    "dados_incompletos"
                )

                continue

            if not tenant_permite_lembretes(
                db,
                tenant_slug=tenant_slug,
            ):
                registrar_ignorado(
                    "lembretes_desativados_tenant"
                )

                continue

            integracao = (
                obter_integracao_whatsapp_ativa(
                    db,
                    tenant_slug=tenant_slug,
                )
            )

            if integracao is None:
                registrar_ignorado(
                    "integracao_whatsapp_ausente"
                )

                continue

            chave = montar_chave_lembrete_24h(
                agendamento
            )

            existente = (
                whatsapp_outbox_service
                .buscar_mensagem_outbox(
                    db,
                    provedor=
                        PROVEDOR_WHATSAPP,

                    chave_idempotencia=
                        chave,
                )
            )

            if existente is not None:
                registrar_ignorado(
                    "ja_enfileirado"
                )

                continue

            elegiveis += 1

            if simular:
                continue

            (
                whatsapp_outbox_service
                .criar_ou_obter_mensagem_outbox(
                    db=db,

                    provedor=
                        PROVEDOR_WHATSAPP,

                    chave_idempotencia=
                        chave,

                    barbearia_slug=
                        tenant_slug,

                    phone_number_id=
                        integracao
                        .phone_number_id,

                    telefone_destino=
                        telefone,

                    texto=
                        montar_texto_lembrete_24h(
                            agendamento
                        ),
                )
            )

            enfileirados += 1

        except HTTPException as erro:
            db.rollback()

            erros.append(
                {
                    "agendamento_id":
                        agendamento.id,

                    "status_code":
                        erro.status_code,

                    "erro":
                        str(
                            erro.detail
                        ),
                }
            )

        except Exception as erro:
            db.rollback()

            erros.append(
                {
                    "agendamento_id":
                        agendamento.id,

                    "status_code":
                        500,

                    "erro":
                        type(
                            erro
                        ).__name__,
                }
            )

    return {
        "simulacao":
            bool(
                simular
            ),

        "candidatos":
            len(
                candidatos
            ),

        "processados":
            processados,

        "elegiveis":
            elegiveis,

        "enfileirados":
            enfileirados,

        "ignorados":
            ignorados,

        "ignorados_por_motivo":
            motivos_ignoracao,

        "falhas":
            len(
                erros
            ),

        "erros":
            erros,
    }
