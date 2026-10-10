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


def carregar_render_yaml() -> str:
    assert (
        RENDER_YAML.exists()
    )

    return RENDER_YAML.read_text(
        encoding="utf-8"
    )


def extrair_bloco_cron(
    *,
    nome: str,
) -> str:
    texto = carregar_render_yaml()

    marcador = (
        f"name: {nome}"
    )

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


def test_cron_outbox_aponta_para_executor_correto():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-outbox",
    )

    assert (
        "type: cron"
        in bloco
    )

    assert (
        "rootDir: backend"
        in bloco
    )

    assert (
        "python scripts/executar_outbox_whatsapp.py --limite 50"
        in bloco
    )

    assert (
        'schedule: "* * * * *"'
        in bloco
    )


def test_cron_outbox_permanece_em_transporte_fake():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-outbox",
    )

    assert (
        "WHATSAPP_TRANSPORT_MODE"
        in bloco
    )

    assert (
        "value: fake"
        in bloco
    )


def test_cron_outbox_nao_possui_opt_in_ou_segredos_meta():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-outbox",
    )

    assert (
        "--permitir-meta"
        not in bloco
    )

    assert (
        "WHATSAPP_ACCESS_TOKEN"
        not in bloco
    )

    assert (
        "WHATSAPP_APP_SECRET"
        not in bloco
    )

    assert (
        "WHATSAPP_VERIFY_TOKEN"
        not in bloco
    )


def test_cron_outbox_mantem_database_url_externa():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-outbox",
    )

    assert (
        "- key: DATABASE_URL"
        in bloco
    )

    assert (
        "sync: false"
        in bloco
    )


def test_cron_lembretes_aponta_para_enfileirador():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-lembretes",
    )

    assert (
        "type: cron"
        in bloco
    )

    assert (
        "rootDir: backend"
        in bloco
    )

    assert (
        "python scripts/enfileirar_lembretes_whatsapp.py"
        in bloco
    )

    assert (
        'schedule: "0 * * * *"'
        in bloco
    )


def test_cron_lembretes_nao_processa_outbox():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-lembretes",
    )

    assert (
        "executar_outbox_whatsapp.py"
        not in bloco
    )

    assert (
        "--processar-outbox"
        not in bloco
    )

    assert (
        "--permitir-meta"
        not in bloco
    )


def test_cron_lembretes_permanece_em_transporte_fake():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-lembretes",
    )

    assert (
        "WHATSAPP_TRANSPORT_MODE"
        in bloco
    )

    assert (
        "value: fake"
        in bloco
    )


def test_cron_lembretes_mantem_database_url_externa():
    bloco = extrair_bloco_cron(
        nome="gesto-app-whatsapp-lembretes",
    )

    assert (
        "- key: DATABASE_URL"
        in bloco
    )

    assert (
        "sync: false"
        in bloco
    )


def test_render_declara_dois_crons_whatsapp():
    texto = carregar_render_yaml()

    assert (
        texto.count(
            "name: gesto-app-whatsapp-outbox"
        )
        == 1
    )

    assert (
        texto.count(
            "name: gesto-app-whatsapp-lembretes"
        )
        == 1
    )


def test_cron_push_aponta_para_executor_correto():
    bloco = extrair_bloco_cron(
        nome="gesto-app-push-outbox",
    )

    assert (
        "type: cron"
        in bloco
    )

    assert (
        "rootDir: backend"
        in bloco
    )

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
        nome="gesto-app-push-outbox",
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
        nome="gesto-app-push-outbox",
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
        nome="gesto-app-push-outbox",
    )

    assert (
        "- key: VAPID_SUBJECT"
        in bloco
    )

    assert (
        "mailto:contato@engenhariadebits.com.br"
        in bloco
    )


def test_render_declara_exatamente_tres_crons():
    texto = carregar_render_yaml()

    assert (
        texto.count(
            "type: cron"
        )
        == 3
    )

    assert (
        texto.count(
            "name: gesto-app-push-outbox"
        )
        == 1
    )
