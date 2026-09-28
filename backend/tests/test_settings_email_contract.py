import importlib.util
from pathlib import Path


BACKEND_DIR = (
    Path(__file__)
    .resolve()
    .parents[1]
)


SETTINGS_PATH = (
    BACKEND_DIR
    / "settings.py"
)


def carregar_settings():
    spec = (
        importlib.util
        .spec_from_file_location(
            "settings_email_contract_test",
            SETTINGS_PATH,
        )
    )

    modulo = (
        importlib.util
        .module_from_spec(
            spec
        )
    )

    spec.loader.exec_module(
        modulo
    )

    return modulo


def test_email_transport_padrao_e_fake():
    modulo = carregar_settings()

    configuracao = modulo.Settings(
        _env_file=None,
    )

    assert (
        configuracao.email_transport_mode
        == "fake"
    )


def test_settings_declaram_configuracao_resend():
    texto = SETTINGS_PATH.read_text(
        encoding="utf-8"
    )

    assert (
        "resend_api_key:"
        in texto
    )

    assert (
        "password_reset_email_from:"
        in texto
    )

    assert (
        "email_http_timeout_seconds:"
        in texto
    )
