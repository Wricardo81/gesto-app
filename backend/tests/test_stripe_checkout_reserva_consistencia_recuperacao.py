"""Verifica consistencia da identidade na recuperacao Stripe."""

import ast
from pathlib import Path
from types import SimpleNamespace

import services.stripe_checkout_reserva_orquestracao as modulo

ROTA = (
    Path(__file__).resolve().parents[1]
    / "routers" / "assinatura_stripe_router.py"
)

FP = "a" * 64
URL = "https://checkout.stripe.com/c/pay/cs_test_nova"


def localizar_bloqueio():
    arvore = ast.parse(ROTA.read_text(encoding="utf-8-sig"))

    central = next(
        n for n in arvore.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "criar_checkout_stripe_para_barbearia"
    )

    protegido = next(
        n for n in central.body
        if isinstance(n, ast.If)
        and "stripe_checkout_reserva_ativa" in ast.unparse(n.test)
    )

    return next(
        n for n in protegido.body
        if isinstance(n, ast.If)
        and ast.unparse(n.test)
        == "resultado_reserva != 'reserva_conquistada'"
    )


def test_resposta_usa_identificador_consultado_pelo_orquestrador():
    bloqueio = localizar_bloqueio()

    retornos = [
        n for n in ast.walk(bloqueio)
        if isinstance(n, ast.Return)
        and isinstance(n.value, ast.Dict)
    ]
    assert len(retornos) == 1

    retorno = retornos[0].value
    pares = {
        chave.value: valor
        for chave, valor in zip(retorno.keys, retorno.values)
        if isinstance(chave, ast.Constant)
    }

    assert ast.unparse(pares["checkout_session_id"]) == (
        "sessao_id_consultada"
    )

    assert ast.unparse(pares["checkout_url"]) == "url_recuperacao"

    codigo = ast.unparse(bloqueio)

    assert "nonlocal sessao_id_consultada" in codigo
    assert "sessao_id_consultada = sessao_id" in codigo

    # A primeira leitura nao deve fornecer o ID da resposta.
    assert "snapshot['stripe_checkout_session_id']" not in (
        ast.unparse(retornos[0])
    )


def test_duas_leituras_com_ids_diferentes_nao_geram_url(
    monkeypatch,
):
    empresa = SimpleNamespace(
        id=15,
        stripe_checkout_session_id=None,
    )

    snapshot_atualizado = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_nova",
        "payload_fingerprint": FP,
        "estado": "sessao_criada",
        "stripe_checkout_session_id": "cs_test_nova",
        "expira_em": None,
    }

    chamadas_remotas = []

    def ler(**kwargs):
        return "reserva_encontrada", snapshot_atualizado

    def consultar_remoto(sessao_id):
        chamadas_remotas.append(sessao_id)
        return {
            "id": "cs_test_antiga",
            "status": "open",
            "mode": "subscription",
            "metadata": {
                "barbearia_id": "15",
                "tentativa_id": "tentativa_nova",
            },
            "url": URL,
        }

    monkeypatch.setattr(
        modulo,
        "consultar_snapshot_reserva_checkout",
        ler,
    )

    resultado = modulo.recuperar_checkout_reservado(
        abrir_sessao=lambda: object(),
        db_comercial=object(),
        tabela=object(),
        barbearia=empresa,
        payload_fingerprint_esperado=FP,
        consultar_sessao_remota=consultar_remoto,
    )

    assert resultado == ("bloquear", None)
    assert chamadas_remotas == ["cs_test_nova"]


def test_fingerprint_divergente_bloqueia_antes_da_rede(
    monkeypatch,
):
    empresa = SimpleNamespace(
        id=15,
        stripe_checkout_session_id=None,
    )

    snapshot = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_nova",
        "payload_fingerprint": "b" * 64,
        "estado": "sessao_criada",
        "stripe_checkout_session_id": "cs_test_nova",
        "expira_em": None,
    }

    consultas = []

    monkeypatch.setattr(
        modulo,
        "consultar_snapshot_reserva_checkout",
        lambda **kwargs: ("reserva_encontrada", snapshot),
    )

    def remoto(sessao_id):
        consultas.append(sessao_id)
        raise AssertionError("Nao deveria consultar Stripe")

    resultado = modulo.recuperar_checkout_reservado(
        abrir_sessao=lambda: object(),
        db_comercial=object(),
        tabela=object(),
        barbearia=empresa,
        payload_fingerprint_esperado=FP,
        consultar_sessao_remota=remoto,
    )

    assert resultado == ("bloquear", None)
    assert consultas == []


def test_falha_remota_nao_devolve_url(monkeypatch):
    empresa = SimpleNamespace(
        id=15,
        stripe_checkout_session_id=None,
    )

    snapshot = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_nova",
        "payload_fingerprint": FP,
        "estado": "sessao_criada",
        "stripe_checkout_session_id": "cs_test_nova",
        "expira_em": None,
    }

    monkeypatch.setattr(
        modulo,
        "consultar_snapshot_reserva_checkout",
        lambda **kwargs: ("reserva_encontrada", snapshot),
    )

    def remoto(sessao_id):
        raise TimeoutError("Timeout simulado")

    resultado = modulo.recuperar_checkout_reservado(
        abrir_sessao=lambda: object(),
        db_comercial=object(),
        tabela=object(),
        barbearia=empresa,
        payload_fingerprint_esperado=FP,
        consultar_sessao_remota=remoto,
    )

    assert resultado == ("investigacao_pendente", None)


def test_flag_permanece_desabilitada_por_padrao():
    arvore = ast.parse(ROTA.read_text(encoding="utf-8-sig"))
    central = next(
        n for n in arvore.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "criar_checkout_stripe_para_barbearia"
    )
    flags = [
        n for n in central.body
        if isinstance(n, ast.If)
        and "stripe_checkout_reserva_ativa" in ast.unparse(n.test)
    ]
    assert len(flags) == 1
    assert ast.unparse(flags[0].test) == (
        "getattr(settings, 'stripe_checkout_reserva_ativa', False)"
    )
