from pathlib import Path


def carregar_admin_js():
    return (
        Path(__file__).parents[2]
        / "frontend"
        / "js"
        / "admin.js"
    ).read_text(
        encoding="utf-8"
    )


def test_risco_confirmacao_tem_janela_de_tres_horas():
    texto = carregar_admin_js()

    assert (
        "JANELA_ATENCAO_CONFIRMACAO_MINUTOS = 180"
        in texto
    )


def test_risco_exige_confirmado_sem_confirmacao_cliente():
    texto = carregar_admin_js()

    assert 'status !== "confirmado"' in texto
    assert "evento?.confirmado_cliente_em" in texto


def test_risco_exige_agendamento_do_dia_e_futuro():
    texto = carregar_admin_js()

    assert "dataEvento !== hoje" in texto
    assert "faltamMinutos < 0" in texto


def test_card_expoe_alerta_de_risco():
    texto = carregar_admin_js()

    assert "badge-risco-confirmacao-agenda" in texto
    assert r"Aten\u00e7\u00e3o: pr\u00f3ximo sem confirma\u00e7\u00e3o" in texto
    assert "risco-confirmacao" in texto
