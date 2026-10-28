"""
Testes da recuperacao conservadora Stripe.

Sem banco ou chamadas reais ao Stripe.
"""

import ast
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest


SERVICO = (
    Path(__file__).resolve().parents[1]
    / "services"
    / "stripe_checkout_reserva_recuperacao.py"
)

arvore = ast.parse(
    SERVICO.read_text(encoding="utf-8-sig")
)

ambiente = {}
exec(
    compile(arvore, str(SERVICO), "exec"),
    ambiente,
)

decidir = ambiente["decidir_recuperacao_reserva_checkout"]

AGORA = datetime(2026, 10, 26, 18, 0, tzinfo=timezone.utc)


def verificar(
    *,
    decisao="reutilizacao_compativel",
    estado="reservado",
    expiracao=None,
    agora=AGORA,
):
    if expiracao is None:
        expiracao = AGORA + timedelta(minutes=10)

    return decidir(
        decisao_leitura=decisao,
        estado_reserva=estado,
        expira_em=expiracao,
        agora_utc=agora,
    )


def test_reserva_vigente_aguarda():
    assert verificar() == "aguardar_operacao"


def test_reserva_vencida_exige_reconciliacao():
    assert verificar(
        expiracao=AGORA - timedelta(seconds=1)
    ) == "reconciliar_reserva"


def test_reserva_no_instante_da_expiracao():
    assert verificar(
        expiracao=AGORA
    ) == "reconciliar_reserva"


def test_sessao_conhecida_vigente():
    assert verificar(
        decisao="recuperar_sessao",
        estado="sessao_criada",
    ) == "recuperar_sessao"


def test_sessao_conhecida_vencida():
    assert verificar(
        decisao="recuperar_sessao",
        estado="sessao_criada",
        expiracao=AGORA - timedelta(seconds=1),
    ) == "verificar_sessao_remota"


@pytest.mark.parametrize(
    "decisao",
    [
        "bloquear",
        "erro_persistencia",
        "reserva_ausente",
        "aguardar_reconciliacao",
        "autorizar_checkout",
        "criar_sessao",
        None,
        True,
    ],
)
def test_decisoes_nao_autorizadas_bloqueadas(decisao):
    assert verificar(decisao=decisao) == "bloquear"


@pytest.mark.parametrize(
    "decisao,estado",
    [
        ("reutilizacao_compativel", "sessao_criada"),
        ("recuperar_sessao", "reservado"),
        ("reutilizacao_compativel", "expirada"),
        ("recuperar_sessao", "concluida"),
        ("reutilizacao_compativel", None),
        ("recuperar_sessao", "desconhecido"),
    ],
)
def test_estado_incompativel_bloqueado(decisao, estado):
    assert verificar(
        decisao=decisao,
        estado=estado,
    ) == "bloquear"


@pytest.mark.parametrize(
    "invalido",
    [
        None,
        "",
        "2026-10-26",
        123,
        datetime(2026, 10, 26, 18, 0),
    ],
)
def test_expiracao_invalida_bloqueada(invalido):
    assert decidir(
        decisao_leitura="reutilizacao_compativel",
        estado_reserva="reservado",
        expira_em=invalido,
        agora_utc=AGORA,
    ) == "bloquear"


@pytest.mark.parametrize(
    "invalido",
    [
        None,
        "",
        123,
        datetime(2026, 10, 26, 18, 0),
    ],
)
def test_relogio_invalido_bloqueado(invalido):
    assert decidir(
        decisao_leitura="reutilizacao_compativel",
        estado_reserva="reservado",
        expira_em=AGORA + timedelta(minutes=10),
        agora_utc=invalido,
    ) == "bloquear"


def test_fusos_horarios_equivalentes():
    horario_local = timezone(timedelta(hours=-3))

    agora_local = AGORA.astimezone(horario_local)
    expiracao_local = (
        AGORA + timedelta(minutes=10)
    ).astimezone(horario_local)

    assert decidir(
        decisao_leitura="reutilizacao_compativel",
        estado_reserva="reservado",
        expira_em=expiracao_local,
        agora_utc=agora_local,
    ) == "aguardar_operacao"


def test_funcao_nao_chama_stripe_ou_banco():
    funcao = next(
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "decidir_recuperacao_reserva_checkout"
    )

    chamadas = {
        ast.unparse(no.func)
        for no in ast.walk(funcao)
        if isinstance(no, ast.Call)
    }

    proibidas = {
        "db.execute",
        "db.commit",
        "db.rollback",
        "stripe.checkout.Session.create",
        "stripe.checkout.Session.retrieve",
        "stripe.checkout.Session.expire",
    }

    assert chamadas.isdisjoint(proibidas)


def test_nenhuma_decisao_autoriza_novo_checkout():
    cenarios = [
        verificar(),
        verificar(expiracao=AGORA),
        verificar(
            decisao="recuperar_sessao",
            estado="sessao_criada",
        ),
        verificar(
            decisao="recuperar_sessao",
            estado="sessao_criada",
            expiracao=AGORA,
        ),
    ]

    assert "criar_checkout" not in cenarios
    assert "autorizar_checkout" not in cenarios
    assert "criar_sessao" not in cenarios
