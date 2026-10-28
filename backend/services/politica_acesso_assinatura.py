from dataclasses import dataclass


@dataclass(frozen=True)
class DecisaoAcessoAssinatura:
    acesso_liberado: bool
    motivo: str


STATUS_ASSINATURA_BLOQUEADOS = frozenset({
    "desativada",
    "cancelada",
    "canceled",
    "unpaid",
    "past_due",
    "mercado_pago_cancelled",
    "mercado_pago_rejected",
    "mercado_pago_refunded",
    "mercado_pago_charged_back",
})

STATUS_PAGAMENTO_BLOQUEADOS = frozenset({
    "cancelado",
    "vencido",
})

STATUS_ASSINATURA_PAGA = frozenset({
    "active",
    "ativa",
    "mercado_pago_aprovado",
})


def decidir_acesso_assinatura(
    *,
    status_assinatura: str | None,
    status_pagamento: str | None,
    trial_valido: bool,
    bloqueio_admin: bool,
    legado_ambiguo: bool,
) -> DecisaoAcessoAssinatura:
    assinatura = str(
        status_assinatura or ""
    ).strip().lower()

    pagamento = str(
        status_pagamento or ""
    ).strip().lower()

    if bloqueio_admin:
        return DecisaoAcessoAssinatura(
            False,
            "BLOQUEIO_ADMINISTRATIVO",
        )

    if legado_ambiguo:
        return DecisaoAcessoAssinatura(
            False,
            "LEGADO_AMBIGUO",
        )

    if assinatura in STATUS_ASSINATURA_BLOQUEADOS:
        return DecisaoAcessoAssinatura(
            False,
            "ASSINATURA_BLOQUEADA",
        )

    if pagamento in STATUS_PAGAMENTO_BLOQUEADOS:
        return DecisaoAcessoAssinatura(
            False,
            "PAGAMENTO_BLOQUEADO",
        )

    if (
        assinatura in STATUS_ASSINATURA_PAGA
        and pagamento == "em_dia"
    ):
        return DecisaoAcessoAssinatura(
            True,
            "ASSINATURA_CONFIRMADA",
        )

    if bool(trial_valido):
        return DecisaoAcessoAssinatura(
            True,
            "TRIAL_VALIDO",
        )

    return DecisaoAcessoAssinatura(
        False,
        "SEM_DIREITO_DE_ACESSO",
    )


@dataclass(frozen=True)
class ClassificacaoEstadoAdministrativo:
    bloqueio_admin: bool
    legado_ambiguo: bool


def classificar_estado_administrativo(
    empresa,
) -> ClassificacaoEstadoAdministrativo:
    """Classifica bloqueio explicito ou ambiguidade legada.

    Esta funcao nao concede acesso nem altera o banco.

    None representa ausencia de classificacao administrativa.
    Empresas legadas com plano_ativo diferente de True
    permanecem ambiguas.
    """
    bloqueio = getattr(
        empresa,
        "acesso_bloqueado_admin",
        None,
    )

    plano_ativo = getattr(
        empresa,
        "plano_ativo",
        None,
    )

    if bloqueio is True:
        return ClassificacaoEstadoAdministrativo(
            bloqueio_admin=True,
            legado_ambiguo=False,
        )

    if bloqueio is False:
        return ClassificacaoEstadoAdministrativo(
            bloqueio_admin=False,
            legado_ambiguo=False,
        )

    return ClassificacaoEstadoAdministrativo(
        bloqueio_admin=False,
        legado_ambiguo=plano_ativo is not True,
    )


def registrar_decisao_administrativa(
    empresa,
    *,
    ativo: bool,
) -> None:
    """Registra uma decisao explicita do Painel Mestre.

    A operacao altera apenas o objeto recebido.
    Persistencia e transacao pertencem a rota chamadora.
    Gateways de pagamento nao devem chamar esta funcao.
    """
    if type(ativo) is not bool:
        raise TypeError(
            "O parametro ativo deve ser booleano."
        )

    empresa.plano_ativo = ativo
    empresa.acesso_bloqueado_admin = not ativo


def decidir_acesso_empresa(
    empresa,
    *,
    trial_valido: bool,
) -> DecisaoAcessoAssinatura:
    """Integra a classificacao administrativa a politica de acesso.

    trial_valido deve ser calculado pelo servico responsavel
    por prazo e quantidade de agendamentos gratuitos.

    Esta funcao nao acessa o banco nem altera o objeto.
    """
    classificacao = classificar_estado_administrativo(
        empresa
    )

    return decidir_acesso_assinatura(
        status_assinatura=getattr(
            empresa,
            "status_assinatura",
            None,
        ),
        status_pagamento=getattr(
            empresa,
            "status_pagamento",
            None,
        ),
        trial_valido=trial_valido,
        bloqueio_admin=classificacao.bloqueio_admin,
        legado_ambiguo=classificacao.legado_ambiguo,
    )
