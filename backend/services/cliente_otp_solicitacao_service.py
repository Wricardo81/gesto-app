
"""Politica persistente de frequencia para solicitacoes OTP."""

from datetime import timedelta

from models import DesafioVerificacaoCliente


INTERVALO_MINIMO_SEGUNDOS = 60
MAXIMO_SOLICITACOES_POR_HORA = 3


def avaliar_limite_solicitacao_otp(
    *,
    db,
    tenant_slug,
    telefone,
    agora,
):
    """Retorna (permitido, segundos_para_tentar_novamente).

    Consulta desafios persistidos no banco.
    Nao cria desafios nem realiza commit.
    """
    inicio_janela = agora - timedelta(hours=1)

    consultas = (
        db.query(DesafioVerificacaoCliente)
        .filter(
            DesafioVerificacaoCliente.barbearia_slug == tenant_slug,
            DesafioVerificacaoCliente.telefone_cliente == telefone,
            DesafioVerificacaoCliente.criado_em > inicio_janela,
        )
        .order_by(
            DesafioVerificacaoCliente.criado_em.desc()
        )
        .all()
    )

    if not consultas:
        return True, 0

    ultima = consultas[0].criado_em

    intervalo = (
        agora - ultima
    ).total_seconds()

    if intervalo < INTERVALO_MINIMO_SEGUNDOS:
        restante = INTERVALO_MINIMO_SEGUNDOS - intervalo
        return False, max(1, int(restante + 0.999999))

    if len(consultas) >= MAXIMO_SOLICITACOES_POR_HORA:
        primeira = consultas[-1].criado_em
        restante = (
            primeira + timedelta(hours=1) - agora
        ).total_seconds()
        return False, max(1, int(restante + 0.999999))

    return True, 0
