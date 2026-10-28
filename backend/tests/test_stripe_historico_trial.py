import ast
import runpy
from datetime import UTC, datetime
from pathlib import Path

BASE = (
    Path(__file__).resolve().parent
    / "test_stripe_ordem_eventos_financeiros.py"
)
ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers" / "assinatura_stripe_router.py"
)


def preparar():
    simulador = runpy.run_path(str(BASE))
    empresa, banco, assinatura, _, evento, _ = (
        simulador["criar_cenario"]()
    )

    arvore = ast.parse(ROUTER.read_text(encoding="utf-8-sig"))
    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "timestamp_para_datetime"
    ]
    assert len(funcoes) == 1

    ambiente = {
        "datetime": datetime,
        "UTC": UTC,
        "Any": object,
    }

    exec(
        compile(
            ast.fix_missing_locations(
                ast.Module(body=funcoes, type_ignores=[])
            ),
            str(ROUTER),
            "exec",
        ),
        ambiente,
    )

    assinatura.__globals__["timestamp_para_datetime"] = (
        ambiente["timestamp_para_datetime"]
    )

    return empresa, banco, assinatura, dict(evento)


def converter(timestamp):
    return datetime.fromtimestamp(
        timestamp, UTC
    ).replace(tzinfo=None)


def test_trialing_para_active_preserva_data_historica():
    empresa, banco, assinatura, evento = preparar()

    fim_trial = 1791200000

    evento.update({
        "status": "trialing",
        "trial_end": fim_trial,
        "current_period_end": 1792592000,
    })

    assinatura(banco, evento, commit=False)

    assert empresa.status_assinatura == "trialing"
    assert empresa.periodo_trial_ate == converter(fim_trial)
    assert empresa.status_pagamento == "trial"

    ativacao = dict(evento)
    ativacao["status"] = "active"
    ativacao["trial_end"] = None

    assinatura(banco, ativacao, commit=False)

    assert empresa.status_assinatura == "active"
    assert empresa.status_pagamento == "em_dia"
    assert empresa.plano_ativo is True
    assert empresa.periodo_trial_ate == converter(fim_trial)
    assert banco.commits == 0


def test_active_sem_trial_end_preserva_historico():
    empresa, banco, assinatura, evento = preparar()

    fim_trial = converter(1791200000)
    empresa.periodo_trial_ate = fim_trial

    evento["status"] = "active"
    assert "trial_end" not in evento

    assinatura(banco, evento, commit=False)

    assert empresa.status_assinatura == "active"
    assert empresa.periodo_trial_ate == fim_trial
    assert empresa.status_pagamento == "em_dia"
    assert banco.commits == 0
