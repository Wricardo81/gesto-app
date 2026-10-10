from dataclasses import dataclass


@dataclass(frozen=True)
class PlanoAssinatura:
    codigo: str
    nome: str
    periodicidade: str
    valor_mensal_equivalente: float
    valor_total: float
    meses: int
    desconto_percentual: int
    stripe_price_env: str


@dataclass(frozen=True)
class PlanoBase:
    codigo: str
    nome: str
    valor_mensal: float
    stripe_price_env_mensal: str


@dataclass(frozen=True)
class PeriodicidadeAssinatura:
    codigo: str
    nome: str
    meses: int
    desconto_percentual: int


PLANOS_BASE = {
    "essencial": PlanoBase(
        codigo="essencial",
        nome="Plano Essencial",
        valor_mensal=59.00,
        stripe_price_env_mensal="stripe_price_essencial",
    ),
    "profissional": PlanoBase(
        codigo="profissional",
        nome="Plano Profissional",
        valor_mensal=129.00,
        stripe_price_env_mensal="stripe_price_profissional",
    ),
    "empresa": PlanoBase(
        codigo="empresa",
        nome="Plano Empresa",
        valor_mensal=299.00,
        stripe_price_env_mensal="stripe_price_empresa",
    ),
}


PERIODICIDADES_ASSINATURA = {
    "mensal": PeriodicidadeAssinatura(
        codigo="mensal",
        nome="Mensal",
        meses=1,
        desconto_percentual=0,
    ),
    "trimestral": PeriodicidadeAssinatura(
        codigo="trimestral",
        nome="Trimestral",
        meses=3,
        desconto_percentual=5,
    ),
    "semestral": PeriodicidadeAssinatura(
        codigo="semestral",
        nome="Semestral",
        meses=6,
        desconto_percentual=10,
    ),
    "anual": PeriodicidadeAssinatura(
        codigo="anual",
        nome="Anual",
        meses=12,
        desconto_percentual=15,
    ),
}


# Compatibilidade com o contrato antigo.
#
# Antes da separacao entre produto e ciclo:
# mensal      -> Plano Essencial
# trimestral  -> Plano Profissional
# anual       -> Plano Empresa
#
# Esses aliases continuam funcionando quando nenhuma periodicidade
# explicita for enviada. Novos fluxos devem usar:
#
# obter_plano_assinatura("profissional", "semestral")
ALIASES_LEGADOS_PLANOS = {
    "mensal": "essencial",
    "trimestral": "profissional",
    "anual": "empresa",
}


PLANO_TESTE_MP = PlanoAssinatura(
    codigo="teste_mp",
    nome="Teste Mercado Pago",
    periodicidade="teste",
    meses=1,
    desconto_percentual=0,
    valor_total=1.00,
    valor_mensal_equivalente=1.00,
    stripe_price_env="stripe_price_teste_mp",
)


def normalizar_codigo(valor: str | None) -> str:
    return str(valor or "").strip().lower()


def obter_periodicidade_assinatura(
    periodicidade: str,
) -> PeriodicidadeAssinatura:
    codigo = normalizar_codigo(periodicidade)

    ciclo = PERIODICIDADES_ASSINATURA.get(codigo)

    if not ciclo:
        raise ValueError(
            "Periodicidade de assinatura invalida."
        )

    return ciclo


def montar_stripe_price_env(
    plano: PlanoBase,
    periodicidade: PeriodicidadeAssinatura,
) -> str:
    # Mantem os nomes atuais de ENV para os planos mensais,
    # evitando quebrar a configuracao ja existente.
    if periodicidade.codigo == "mensal":
        return plano.stripe_price_env_mensal

    return (
        f"stripe_price_{plano.codigo}_"
        f"{periodicidade.codigo}"
    )


def montar_plano_assinatura(
    plano: PlanoBase,
    periodicidade: PeriodicidadeAssinatura,
) -> PlanoAssinatura:
    valor_bruto = (
        plano.valor_mensal
        * periodicidade.meses
    )

    fator_desconto = (
        1
        - periodicidade.desconto_percentual / 100
    )

    valor_total = round(
        valor_bruto * fator_desconto,
        2,
    )

    valor_mensal_equivalente = round(
        valor_total / periodicidade.meses,
        2,
    )

    return PlanoAssinatura(
        codigo=plano.codigo,
        nome=plano.nome,
        periodicidade=periodicidade.codigo,
        valor_mensal_equivalente=valor_mensal_equivalente,
        valor_total=valor_total,
        meses=periodicidade.meses,
        desconto_percentual=periodicidade.desconto_percentual,
        stripe_price_env=montar_stripe_price_env(
            plano,
            periodicidade,
        ),
    )


def obter_plano_assinatura(
    codigo: str,
    periodicidade: str | None = None,
) -> PlanoAssinatura:
    codigo_normalizado = normalizar_codigo(
        codigo
    )

    # Plano tecnico preservado exatamente como antes.
    if codigo_normalizado == "teste_mp":
        return PLANO_TESTE_MP

    periodicidade_normalizada = (
        normalizar_codigo(periodicidade)
        if periodicidade is not None
        else ""
    )

    # Compatibilidade temporaria com chamadas antigas.
    if (
        not periodicidade_normalizada
        and codigo_normalizado
        in ALIASES_LEGADOS_PLANOS
    ):
        codigo_normalizado = (
            ALIASES_LEGADOS_PLANOS[
                codigo_normalizado
            ]
        )
        periodicidade_normalizada = "mensal"

    plano = PLANOS_BASE.get(
        codigo_normalizado
    )

    if not plano:
        raise ValueError(
            "Plano de assinatura invalido."
        )

    if not periodicidade_normalizada:
        periodicidade_normalizada = "mensal"

    ciclo = obter_periodicidade_assinatura(
        periodicidade_normalizada
    )

    return montar_plano_assinatura(
        plano,
        ciclo,
    )


def listar_planos_assinatura() -> list[dict]:
    # Mantem o contrato atual do endpoint:
    # tres planos principais, inicialmente mensais.
    return [
        obter_plano_assinatura(
            codigo,
            "mensal",
        ).__dict__
        for codigo in (
            "essencial",
            "profissional",
            "empresa",
        )
    ]


def listar_periodicidades_assinatura() -> list[dict]:
    return [
        ciclo.__dict__
        for ciclo in PERIODICIDADES_ASSINATURA.values()
    ]