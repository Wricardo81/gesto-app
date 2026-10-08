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


def test_risco_expoe_acao_principal_de_confirmacao():
    texto = carregar_admin_js()

    assert "acao-risco-confirmacao" in texto
    assert r"Pedir confirma\u00e7\u00e3o" in texto
    assert "'confirmacao_pendente'" in texto


def test_confirmacao_pendente_reutiliza_whatsapp_existente():
    texto = carregar_admin_js()

    assert (
        'tipo === "confirmacao_pendente"'
        in texto
    )

    assert (
        r"Pode confirmar sua presen\u00e7a, por favor?"
        in texto
    )

    assert (
        "abrirWhatsAppAgendamento("
        in texto
    )


def test_organizador_preserva_acao_de_risco_como_principal():
    texto = carregar_admin_js()

    inicio = texto.index(
        "function organizarAcoesAgendaVisualAdmin()"
    )

    trecho = texto[inicio:inicio + 5000]

    assert (
        'botao.classList.contains('
        in trecho
    )

    assert (
        '"acao-risco-confirmacao"'
        in trecho
    )


def test_whatsapp_carrega_nome_publico_sem_fallback_para_slug():
    texto = carregar_admin_js()

    assert (
        "async function garantirNomePublicoEmpresaWhatsAppAdmin()"
        in texto
    )

    assert (
        "await garantirNomePublicoEmpresaWhatsAppAdmin();"
        in texto
    )

    assert (
        "configuracoesAdminCache?.nome_estabelecimento"
        in texto
    )

    inicio = texto.index(
        "function montarMensagemWhatsAppAgendamento("
    )

    fim = texto.find(
        "\nfunction ",
        inicio + 10,
    )

    trecho = texto[
        inicio:
        fim if fim != -1 else len(texto)
    ]

    assert (
        "obterNomePublicoEmpresaWhatsAppAdmin()"
        in trecho
    )

    assert (
        "|| tenantSlugLogado"
        not in trecho
    )
