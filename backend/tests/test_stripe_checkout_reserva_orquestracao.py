from types import SimpleNamespace

import pytest

import services.stripe_checkout_reserva_orquestracao as modulo

FP = "a" * 64
URL = "https://checkout.stripe.com/c/pay/cs_test_827"


def empresa(**mudancas):
    dados = {"id": 15, "stripe_checkout_session_id": None}
    dados.update(mudancas)
    return SimpleNamespace(**dados)


def snapshot(**mudancas):
    dados = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_827",
        "payload_fingerprint": FP,
        "estado": "sessao_criada",
        "stripe_checkout_session_id": "cs_test_827",
        "expira_em": None,
    }
    dados.update(mudancas)
    return dados


def remota(**mudancas):
    dados = {
        "id": "cs_test_827",
        "mode": "subscription",
        "status": "open",
        "metadata": {
            "barbearia_id": "15",
            "tentativa_id": "tentativa_827",
        },
        "url": URL,
    }
    dados.update(mudancas)
    return dados


def executar(
    monkeypatch,
    *,
    dados=None,
    emp=None,
    fingerprint=FP,
    situacao="reserva_encontrada",
    remoto=None,
    falha_remota=False,
):
    chamadas = {"leitura": 0, "remota": 0, "ids": []}
    snapshot_local = snapshot() if dados is None else dados
    empresa_local = empresa() if emp is None else emp
    remoto_local = remota() if remoto is None else remoto

    def ler(**kwargs):
        chamadas["leitura"] += 1
        assert kwargs["barbearia_id"] == empresa_local.id
        assert kwargs["db_comercial"] is comercial
        return situacao, (
            snapshot_local if situacao == "reserva_encontrada" else None
        )

    def consultar(sessao_id):
        chamadas["remota"] += 1
        chamadas["ids"].append(sessao_id)
        if falha_remota:
            raise TimeoutError("Timeout simulado")
        return remoto_local

    comercial = object()
    monkeypatch.setattr(
        modulo,
        "consultar_snapshot_reserva_checkout",
        ler,
    )

    resultado = modulo.recuperar_checkout_reservado(
        abrir_sessao=lambda: object(),
        db_comercial=comercial,
        tabela=object(),
        barbearia=empresa_local,
        payload_fingerprint_esperado=fingerprint,
        consultar_sessao_remota=consultar,
    )

    return resultado, chamadas


def test_recuperacao_valida_faz_uma_consulta_remota(monkeypatch):
    resultado, chamadas = executar(monkeypatch)

    assert resultado == ("recuperar_sessao_existente", URL)
    assert chamadas["leitura"] == 1
    assert chamadas["remota"] == 1
    assert chamadas["ids"] == ["cs_test_827"]


@pytest.mark.parametrize("mudancas", [
    {"barbearia_id": 16},
    {"payload_fingerprint": "b" * 64},
    {"tentativa_id": "tentativa invalida"},
    {"estado": "reservado"},
    {"stripe_checkout_session_id": None},
    {"stripe_checkout_session_id": "id_invalido"},
])
def test_reserva_invalida_nao_consulta_stripe(
    monkeypatch, mudancas
):
    resultado, chamadas = executar(
        monkeypatch,
        dados=snapshot(**mudancas),
    )
    assert resultado[1] is None
    assert chamadas["remota"] == 0


def test_fingerprint_divergente_nao_consulta_stripe(monkeypatch):
    resultado, chamadas = executar(
        monkeypatch, fingerprint="b" * 64
    )
    assert resultado == ("bloquear", None)
    assert chamadas["remota"] == 0


def test_vinculo_comercial_conflitante_nao_consulta_stripe(
    monkeypatch,
):
    resultado, chamadas = executar(
        monkeypatch,
        emp=empresa(stripe_checkout_session_id="cs_test_outra"),
    )
    assert resultado == ("bloquear", None)
    assert chamadas["remota"] == 0


@pytest.mark.parametrize("situacao", [
    "reserva_ausente",
    "erro_persistencia",
    "erro_isolamento",
    "bloquear",
])
def test_leitura_nao_autorizada_bloqueia_rede(
    monkeypatch, situacao
):
    resultado, chamadas = executar(
        monkeypatch, situacao=situacao
    )
    assert resultado == (situacao, None)
    assert chamadas["remota"] == 0


def test_timeout_remoto_nao_recria_checkout(monkeypatch):
    resultado, chamadas = executar(
        monkeypatch, falha_remota=True
    )
    assert resultado == ("investigacao_pendente", None)
    assert chamadas["remota"] == 1


@pytest.mark.parametrize("estado,esperada", [
    ("complete", "verificar_assinatura"),
    ("expired", "reconciliacao_manual"),
    ("desconhecido", "bloquear"),
])
def test_estado_remoto_nao_aberto_sem_url(
    monkeypatch, estado, esperada
):
    resultado, chamadas = executar(
        monkeypatch, remoto=remota(status=estado)
    )
    assert resultado == (esperada, None)
    assert chamadas["remota"] == 1


def test_metadata_remota_divergente_bloqueia(monkeypatch):
    resultado, chamadas = executar(
        monkeypatch,
        remoto=remota(
            metadata={
                "barbearia_id": "15",
                "tentativa_id": "outra_tentativa",
            }
        ),
    )
    assert resultado == ("bloquear", None)
    assert chamadas["remota"] == 1


def test_identificador_remoto_divergente_bloqueia(monkeypatch):
    resultado, chamadas = executar(
        monkeypatch, remoto=remota(id="cs_test_outra")
    )
    assert resultado == ("bloquear", None)
    assert chamadas["remota"] == 1


def test_servico_nao_cria_checkout_nem_confirma_pagamento():
    import ast
    from pathlib import Path

    caminho = (
        Path(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_orquestracao.py"
    )

    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    chamadas = {
        ast.unparse(no.func)
        for no in ast.walk(arvore)
        if isinstance(no, ast.Call)
    }

    assert "stripe.checkout.Session.create" not in chamadas
    assert "db.commit" not in chamadas
    assert "db_comercial.commit" not in chamadas
    assert "sessao.commit" not in chamadas
