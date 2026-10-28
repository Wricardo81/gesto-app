"""Recursos comerciais disponiveis por plano BitsAgenda OS.

Esta politica nao substitui autenticacao, autorizacao
operacional ou a politica de acesso da assinatura.
"""

from services.planos_service import ALIASES_LEGADOS_PLANOS


RECURSO_GESTAO_SERVICOS = "gestao_servicos"
RECURSO_COMISSOES_REPASSES = "comissoes_repasses"
RECURSO_FINANCEIRO_DETALHADO = "financeiro_detalhado"
RECURSO_RELATORIOS_FINANCEIROS = "relatorios_financeiros"


RECURSOS_POR_PLANO = {
    "teste": frozenset({
        RECURSO_GESTAO_SERVICOS,
    }),
    "essencial": frozenset({
        RECURSO_GESTAO_SERVICOS,
    }),
    "profissional": frozenset({
        RECURSO_GESTAO_SERVICOS,
        RECURSO_COMISSOES_REPASSES,
        RECURSO_FINANCEIRO_DETALHADO,
        RECURSO_RELATORIOS_FINANCEIROS,
    }),
    "empresa": frozenset({
        RECURSO_GESTAO_SERVICOS,
        RECURSO_COMISSOES_REPASSES,
        RECURSO_FINANCEIRO_DETALHADO,
        RECURSO_RELATORIOS_FINANCEIROS,
    }),
}


def normalizar_plano_recursos(
    plano_codigo: str | None,
) -> str:
    codigo = str(plano_codigo or "").strip().lower()

    return ALIASES_LEGADOS_PLANOS.get(
        codigo,
        codigo,
    )


def plano_permite_recurso(
    plano_codigo: str | None,
    recurso: str,
) -> bool:
    codigo = normalizar_plano_recursos(plano_codigo)

    recursos = RECURSOS_POR_PLANO.get(codigo)

    if recursos is None:
        return False

    return recurso in recursos
