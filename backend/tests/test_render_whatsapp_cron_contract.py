from pathlib import Path


ROOT = (
    Path(__file__)
    .resolve()
    .parents[2]
)

RENDER_YAML = (
    ROOT
    / "render.yaml"
)

WHATSAPP_OUTBOX_SCRIPT = (
    ROOT
    / "backend"
    / "scripts"
    / "executar_outbox_whatsapp.py"
)

WHATSAPP_LEMBRETES_SCRIPT = (
    ROOT
    / "backend"
    / "scripts"
    / "enfileirar_lembretes_whatsapp.py"
)


def carregar_render_yaml() -> str:
    assert RENDER_YAML.exists()

    return RENDER_YAML.read_text(
        encoding="utf-8"
    )


def extrair_bloco_cron(
    *,
    nome: str,
) -> str:
    texto = carregar_render_yaml()

    marcador = f"name: {nome}"

    indice = texto.find(
        marcador
    )

    assert indice >= 0

    inicio = texto.rfind(
        "  - type: cron",
        0,
        indice,
    )

    assert inicio >= 0

    proximo = texto.find(
        "\n  - type: cron",
        indice,
    )

    if proximo < 0:
        proximo = len(
            texto
        )

    return texto[
        inicio:proximo
    ]


def test_cron_push_aponta_para_executor_correto():
    bloco = extrair_bloco_cron(
        nome="bitsagenda-push-outbox",
    )

    assert "type: cron" in bloco
    assert "rootDir: backend" in bloco

    assert (
        "python scripts/executar_outbox_push.py --limite 50"
        in bloco
    )

    assert (
        'schedule: "* * * * *"'
        in bloco
    )


def test_cron_push_mantem_database_url_externa():
    bloco = extrair_bloco_cron(
        nome="bitsagenda-push-outbox",
    )

    assert (
        "- key: DATABASE_URL"
        in bloco
    )

    assert (
        "sync: false"
        in bloco
    )


def test_cron_push_recebe_chave_vapid_privada_externa():
    bloco = extrair_bloco_cron(
        nome="bitsagenda-push-outbox",
    )

    assert (
        "- key: VAPID_PRIVATE_KEY"
        in bloco
    )

    assert (
        "sync: false"
        in bloco
    )

    assert (
        "VAPID_PUBLIC_KEY"
        not in bloco
    )


def test_cron_push_define_subject_vapid():
    bloco = extrair_bloco_cron(
        nome="bitsagenda-push-outbox",
    )

    assert (
        "- key: VAPID_SUBJECT"
        in bloco
    )

    assert (
        "mailto:contato@engenhariadebits.com.br"
        in bloco
    )


def test_render_declara_exatamente_um_cron_ativo():
    texto = carregar_render_yaml()

    assert (
        texto.count(
            "type: cron"
        )
        == 1
    )

    assert (
        texto.count(
            "name: bitsagenda-push-outbox"
        )
        == 1
    )


def test_render_nao_ativa_crons_whatsapp():
    texto = carregar_render_yaml()

    assert (
        "whatsapp-outbox"
        not in texto
    )

    assert (
        "whatsapp-lembretes"
        not in texto
    )

    assert (
        "WHATSAPP_TRANSPORT_MODE"
        not in texto
    )

    assert (
        "executar_outbox_whatsapp.py"
        not in texto
    )

    assert (
        "enfileirar_lembretes_whatsapp.py"
        not in texto
    )


def test_scripts_whatsapp_continuam_preparados():
    assert (
        WHATSAPP_OUTBOX_SCRIPT.exists()
    )

    assert (
        WHATSAPP_LEMBRETES_SCRIPT.exists()
    )
