"""Regressoes estruturais da recuperacao protegida."""

import ast
from pathlib import Path

ROTA = (
    Path(__file__).resolve().parents[1]
    / "routers" / "assinatura_stripe_router.py"
)


def localizar():
    arvore = ast.parse(ROTA.read_text(encoding="utf-8-sig"))
    central = next(
        n for n in arvore.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "criar_checkout_stripe_para_barbearia"
    )
    ramo = next(
        n for n in central.body
        if isinstance(n, ast.If)
        and "stripe_checkout_reserva_ativa" in ast.unparse(n.test)
    )
    bloqueio = next(
        n for n in ramo.body
        if isinstance(n, ast.If)
        and ast.unparse(n.test)
        == "resultado_reserva != 'reserva_conquistada'"
    )
    return ramo, bloqueio


def test_flag_desabilitada_por_padrao():
    ramo, _ = localizar()
    assert ast.unparse(ramo.test) == (
        "getattr(settings, 'stripe_checkout_reserva_ativa', False)"
    )


def test_recuperacao_fica_no_bloqueio_da_reserva():
    _, bloqueio = localizar()
    chamadas = {
        ast.unparse(n.func)
        for n in ast.walk(bloqueio)
        if isinstance(n, ast.Call)
    }
    assert "consultar_snapshot_reserva_checkout" in chamadas
    assert "recuperar_checkout_reservado" in chamadas
    assert "stripe.checkout.Session.retrieve" in chamadas
    assert "stripe.checkout.Session.create" not in chamadas
    assert "db.commit" not in chamadas


def test_fingerprint_utiliza_tentativa_persistida():
    _, bloqueio = localizar()
    codigo = ast.unparse(bloqueio)

    assert "snapshot.get('tentativa_id')" in codigo
    assert "tentativa_id=tentativa_persistida" in codigo
    assert "retornar_parametros=True" in codigo
    assert "gerar_fingerprint_payload_checkout" in codigo
    assert "payload_fingerprint_esperado=fingerprint_recuperacao" in codigo


def test_consulta_remota_somente_por_callback():
    _, bloqueio = localizar()
    chamadas = [
        n for n in ast.walk(bloqueio)
        if isinstance(n, ast.Call)
        and ast.unparse(n.func)
        == "stripe.checkout.Session.retrieve"
    ]
    assert len(chamadas) == 1

    funcoes = [
        n for n in ast.walk(bloqueio)
        if isinstance(n, ast.FunctionDef)
        and n.name == "consultar_sessao_reservada"
    ]
    assert len(funcoes) == 1
    assert chamadas[0] in list(ast.walk(funcoes[0]))


def test_falha_termina_em_bloqueio():
    _, bloqueio = localizar()

    # O retorno dentro do callback remoto nao e retorno comercial.
    assert isinstance(bloqueio.body[-1], ast.Raise)

    retornos_comerciais = [
        n for n in ast.walk(bloqueio)
        if isinstance(n, ast.Return)
        and isinstance(n.value, ast.Dict)
    ]

    assert len(retornos_comerciais) == 1
    codigo_retorno = ast.unparse(retornos_comerciais[0])
    assert "url_recuperacao" in codigo_retorno


def test_fluxo_legado_permanece_isolado():
    ramo, _ = localizar()

    legado = "\n".join(
        ast.unparse(n) for n in ramo.orelse
    )
    assert "criar_sessao_checkout_stripe" in legado
    assert "erro_stripe_customer_invalido" in legado
    assert "recuperar_checkout_reservado" not in legado
