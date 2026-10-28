from types import SimpleNamespace

import pytest

from services.stripe_checkout_reserva_validacao_remota import (
    validar_checkout_reservado_para_recuperacao as validar,
)

URL = "https://checkout.stripe.com/c/pay/cs_test_824"


def empresa(sessao=None):
    return SimpleNamespace(
        id=15,
        stripe_checkout_session_id=sessao,
    )


def reserva(**mudancas):
    dados = dict(
        barbearia_id=15,
        tentativa_id="tentativa_824",
        estado="sessao_criada",
        stripe_checkout_session_id="cs_test_824",
    )
    dados.update(mudancas)
    return SimpleNamespace(**dados)


def remota(**mudancas):
    dados = dict(
        id="cs_test_824",
        status="open",
        mode="subscription",
        metadata={
            "barbearia_id": "15",
            "tentativa_id": "tentativa_824",
        },
        url=URL,
    )
    dados.update(mudancas)
    return dados


def test_recupera_sessao_validada_sem_vinculo_comercial():
    assert validar(
        barbearia=empresa(),
        reserva=reserva(),
        sessao_remota=remota(),
    ) == ("recuperar_sessao_existente", URL)


def test_recupera_sessao_com_vinculo_comercial_igual():
    assert validar(
        barbearia=empresa("cs_test_824"),
        reserva=reserva(),
        sessao_remota=remota(),
    ) == ("recuperar_sessao_existente", URL)


def test_bloqueia_vinculo_comercial_conflitante():
    assert validar(
        barbearia=empresa("cs_test_outra"),
        reserva=reserva(),
        sessao_remota=remota(),
    ) == ("bloquear", None)


@pytest.mark.parametrize("mudancas", [
    {"barbearia_id": 16},
    {"tentativa_id": "tentativa_outra"},
    {"estado": "reservado"},
    {"stripe_checkout_session_id": None},
    {"stripe_checkout_session_id": "cs_test_outra"},
])
def test_reserva_incompativel_nao_recupera(mudancas):
    decisao, url = validar(
        barbearia=empresa(),
        reserva=reserva(**mudancas),
        sessao_remota=remota(),
    )
    assert (decisao, url) == ("bloquear", None)


@pytest.mark.parametrize("mudancas", [
    {"id": "cs_test_outra"},
    {"mode": "payment"},
    {"metadata": {
        "barbearia_id": "16",
        "tentativa_id": "tentativa_824",
    }},
    {"metadata": {
        "barbearia_id": "15",
        "tentativa_id": "tentativa_outra",
    }},
])
def test_identidade_remota_divergente_bloqueia(mudancas):
    assert validar(
        barbearia=empresa(),
        reserva=reserva(),
        sessao_remota=remota(**mudancas),
    ) == ("bloquear", None)


@pytest.mark.parametrize("status,decisao", [
    ("complete", "verificar_assinatura"),
    ("expired", "reconciliacao_manual"),
    ("desconhecido", "bloquear"),
])
def test_estado_nao_aberto_nunca_entrega_url(status, decisao):
    assert validar(
        barbearia=empresa(),
        reserva=reserva(),
        sessao_remota=remota(status=status),
    ) == (decisao, None)


@pytest.mark.parametrize("url", [
    None,
    "",
    "http://checkout.stripe.com/checkout",
    "javascript:alert(1)",
    "https://usuario:senha@checkout.stripe.com/x",
    "https://checkout.stripe.com/x#fragmento",
])
def test_url_invalida_nao_e_entregue(url):
    assert validar(
        barbearia=empresa(),
        reserva=reserva(),
        sessao_remota=remota(url=url),
    ) == ("bloquear", None)


def test_ausencia_de_evidencia_remota_nao_autoriza_checkout():
    assert validar(
        barbearia=empresa(),
        reserva=reserva(),
        sessao_remota=None,
    ) == ("investigacao_pendente", None)


def test_recuperacao_nao_altera_os_objetos():
    empresa_local = empresa()
    reserva_local = reserva()
    sessao_remota = remota()

    antes = dict(vars(empresa_local))
    antes_reserva = dict(vars(reserva_local))
    antes_remota = {
        **sessao_remota,
        "metadata": dict(sessao_remota["metadata"]),
    }

    validar(
        barbearia=empresa_local,
        reserva=reserva_local,
        sessao_remota=sessao_remota,
    )

    assert vars(empresa_local) == antes
    assert vars(reserva_local) == antes_reserva
    assert sessao_remota == antes_remota


def test_validador_nao_executa_stripe_nem_banco():
    import ast
    from pathlib import Path

    caminho = (
        Path(__file__).resolve().parents[1]
        / "services"
        / "stripe_checkout_reserva_validacao_remota.py"
    )
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    chamadas = {
        ast.unparse(no.func)
        for no in ast.walk(arvore)
        if isinstance(no, ast.Call)
    }

    assert "stripe.checkout.Session.create" not in chamadas
    assert "stripe.checkout.Session.retrieve" not in chamadas
    assert "db.commit" not in chamadas
    assert "db.execute" not in chamadas
