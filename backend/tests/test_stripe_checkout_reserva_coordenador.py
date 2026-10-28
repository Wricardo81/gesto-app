from types import SimpleNamespace

import pytest

from services.stripe_checkout_reserva_coordenador import (
    decidir_recuperacao_snapshot_checkout as decidir,
)

FP = "a" * 64
URL = "https://checkout.stripe.com/c/pay/cs_test_826"


def empresa(sessao=None, empresa_id=15):
    return SimpleNamespace(
        id=empresa_id,
        stripe_checkout_session_id=sessao,
    )


def snapshot(**alteracoes):
    dados = {
        "barbearia_id": 15,
        "tentativa_id": "tentativa_826",
        "payload_fingerprint": FP,
        "estado": "sessao_criada",
        "stripe_checkout_session_id": "cs_test_826",
        "expira_em": None,
    }
    dados.update(alteracoes)
    return dados


def remota(**alteracoes):
    dados = {
        "id": "cs_test_826",
        "status": "open",
        "mode": "subscription",
        "metadata": {
            "barbearia_id": "15",
            "tentativa_id": "tentativa_826",
        },
        "url": URL,
    }
    dados.update(alteracoes)
    return dados


def executar(*, emp=None, dados=None, fp=FP, remoto=None):
    return decidir(
        barbearia=empresa() if emp is None else emp,
        snapshot=snapshot() if dados is None else dados,
        payload_fingerprint_esperado=fp,
        sessao_remota=remota() if remoto is None else remoto,
    )


def test_recupera_sessao_valida_sem_vinculo_comercial():
    assert executar() == ("recuperar_sessao_existente", URL)


def test_recupera_com_vinculo_comercial_igual():
    assert executar(
        emp=empresa("cs_test_826")
    ) == ("recuperar_sessao_existente", URL)


def test_bloqueia_vinculo_comercial_conflitante():
    assert executar(emp=empresa("cs_test_outra")) == (
        "bloquear", None
    )


def test_bloqueia_fingerprint_divergente():
    assert executar(fp="b" * 64) == ("bloquear", None)


@pytest.mark.parametrize("alteracoes", [
    {"barbearia_id": 16},
    {"tentativa_id": "tentativa_outra"},
    {"tentativa_id": ""},
    {"payload_fingerprint": "c" * 64},
    {"payload_fingerprint": "invalido"},
    {"estado": "reservado"},
    {"estado": "outro"},
])
def test_snapshot_incompativel_nao_entrega_url(alteracoes):
    decisao, url = executar(dados=snapshot(**alteracoes))
    assert url is None
    assert decisao in ("bloquear", "aguardar_reconciliacao")


@pytest.mark.parametrize("alteracoes", [
    {"id": "cs_test_outra"},
    {"status": "complete"},
    {"status": "expired"},
    {"mode": "payment"},
    {"metadata": {
        "barbearia_id": "16",
        "tentativa_id": "tentativa_826",
    }},
    {"metadata": {
        "barbearia_id": "15",
        "tentativa_id": "tentativa_outra",
    }},
    {"url": "http://checkout.stripe.com/checkout"},
    {"url": "javascript:alert(1)"},
])
def test_remoto_incompativel_nao_entrega_url(alteracoes):
    decisao, url = executar(remoto=remota(**alteracoes))
    assert url is None
    assert decisao != "recuperar_sessao_existente"


def test_sem_evidencia_remota_requer_investigacao():
    assert decidir(
        barbearia=empresa(),
        snapshot=snapshot(),
        payload_fingerprint_esperado=FP,
        sessao_remota=None,
    ) == ("investigacao_pendente", None)


def test_sem_sessao_registrada_nao_autoriza_nova_criacao():
    assert executar(
        dados=snapshot(
            estado="reservado",
            stripe_checkout_session_id=None,
        )
    ) == ("aguardar_reconciliacao", None)


def test_dados_originais_nao_sao_modificados():
    e = empresa()
    s = snapshot()
    r = remota()

    antes_e = vars(e).copy()
    antes_s = s.copy()
    antes_r = {
        **r,
        "metadata": r["metadata"].copy(),
    }

    assert executar(emp=e, dados=s, remoto=r)[0] == (
        "recuperar_sessao_existente"
    )

    assert vars(e) == antes_e
    assert s == antes_s
    assert r == antes_r


def test_coordenador_nao_faz_operacoes_externas():
    import ast
    from pathlib import Path

    p = (
        Path(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_coordenador.py"
    )
    arvore = ast.parse(p.read_text(encoding="utf-8"))

    chamadas = {
        ast.unparse(n.func)
        for n in ast.walk(arvore)
        if isinstance(n, ast.Call)
    }

    assert "stripe.checkout.Session.create" not in chamadas
    assert "stripe.checkout.Session.retrieve" not in chamadas
    assert "db.execute" not in chamadas
    assert "db.commit" not in chamadas
