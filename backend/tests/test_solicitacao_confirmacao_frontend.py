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


def test_whatsapp_persistira_solicitacao_antes_da_mensagem():
    texto = carregar_admin_js()

    assert "/solicitacao-confirmacao" in texto
    assert 'tipo === "confirmacao_pendente"' in texto
    assert "method: \"PUT\"" in texto


def test_card_expoe_contato_de_confirmacao_iniciado():
    texto = carregar_admin_js()

    assert "badge-solicitacao-confirmacao-agenda" in texto

    assert (
        r"Contato de confirma\u00e7\u00e3o iniciado"
        in texto
    )


def test_acao_indica_quando_sera_repetida():
    texto = carregar_admin_js()

    assert "evento.confirmacao_solicitada_em" in texto
    assert "Pedir novamente" in texto


def test_reenvio_aplica_cooldown_de_15_minutos():
    texto = carregar_admin_js()

    assert (
        "COOLDOWN_SOLICITACAO_CONFIRMACAO_MINUTOS = 15"
        in texto
    )

    assert "obterEstadoReenvioConfirmacaoAdmin" in texto
    assert "minutosRestantes" in texto
    assert '"disabled"' in texto
    assert '"Aguarde "' in texto


def test_card_mostra_tempo_desde_solicitacao():
    texto = carregar_admin_js()

    assert (
        "formatarTempoSolicitacaoConfirmacaoAdmin"
        in texto
    )

    assert (
        r"Contato de confirma\u00e7\u00e3o iniciado h\u00e1 "
        in texto
    )
