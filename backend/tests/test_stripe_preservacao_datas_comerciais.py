import ast
import runpy
from datetime import UTC, datetime
from pathlib import Path


TESTES = Path(__file__).resolve().parent
ROUTER = TESTES.parent / "routers" / "assinatura_stripe_router.py"
BASE = TESTES / "test_stripe_ordem_eventos_financeiros.py"


def preparar():
    simulador = runpy.run_path(str(BASE))
    empresa, banco, assinatura, _, evento, _ = (
        simulador["criar_cenario"]()
    )

    arvore = ast.parse(ROUTER.read_text(encoding="utf-8-sig"))
    funcoes = [
        no
        for no in arvore.body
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

    # O simulador original substitui a conversao por lambda.
    # Aqui usamos a funcao verdadeira do router.
    assinatura.__globals__["timestamp_para_datetime"] = (
        ambiente["timestamp_para_datetime"]
    )

    return empresa, banco, assinatura, dict(evento)


def utc_ingenuo(timestamp):
    return datetime.fromtimestamp(
        timestamp, UTC
    ).replace(tzinfo=None)


def test_timestamp_valido_atualiza_datas():
    empresa, banco, assinatura, evento = preparar()

    evento.update({
        "current_period_start": 1790000000,
        "current_period_end": 1792592000,
        "trial_end": 1791200000,
    })

    assinatura(banco, evento, commit=False)

    assert empresa.assinatura_iniciada_em == utc_ingenuo(1790000000)
    assert empresa.assinatura_renova_em == utc_ingenuo(1792592000)
    assert empresa.periodo_trial_ate == utc_ingenuo(1791200000)
    assert banco.commits == 0


def test_campos_ausentes_nao_apagam_inicio_e_renovacao():
    empresa, banco, assinatura, evento = preparar()

    inicio = utc_ingenuo(1780000000)
    renovacao = utc_ingenuo(1782592000)

    empresa.assinatura_iniciada_em = inicio
    empresa.assinatura_renova_em = renovacao

    assert "current_period_start" not in evento
    assert "current_period_end" not in evento

    assinatura(banco, evento, commit=False)

    assert empresa.assinatura_iniciada_em == inicio
    assert empresa.assinatura_renova_em == renovacao
    assert banco.commits == 0


def test_timestamps_invalidos_nao_apagam_datas_validas():
    empresa, banco, assinatura, evento = preparar()

    inicio = utc_ingenuo(1780000000)
    renovacao = utc_ingenuo(1782592000)
    trial = utc_ingenuo(1781000000)

    empresa.assinatura_iniciada_em = inicio
    empresa.assinatura_renova_em = renovacao
    empresa.periodo_trial_ate = trial

    evento.update({
        "current_period_start": "invalido",
        "current_period_end": "invalido",
        "trial_end": "invalido",
    })

    assinatura(banco, evento, commit=False)

    assert empresa.assinatura_iniciada_em == inicio
    assert empresa.assinatura_renova_em == renovacao
    assert empresa.periodo_trial_ate == trial
    assert banco.commits == 0
