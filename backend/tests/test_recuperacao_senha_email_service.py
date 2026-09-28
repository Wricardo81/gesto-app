import pytest

from services import (
    recuperacao_senha_email_service
    as email_service
)


class RespostaFake:
    def __init__(
        self,
        *,
        ok=True,
        dados=None,
    ):
        self.ok = ok
        self._dados = (
            dados
            if dados is not None
            else {}
        )

    def json(
        self,
    ):
        return self._dados


def test_transporte_fake_nao_chama_rede(
    monkeypatch,
):
    monkeypatch.setattr(
        email_service.settings,
        "email_transport_mode",
        "fake",
    )

    def falhar_se_chamar_rede(
        *args,
        **kwargs,
    ):
        raise AssertionError(
            "Transporte fake nao pode chamar rede."
        )

    monkeypatch.setattr(
        email_service.requests,
        "post",
        falhar_se_chamar_rede,
    )

    resultado = (
        email_service
        .enviar_email_recuperacao_senha(
            email_destino=
                "gestor@example.com",

            token=
                "token-secreto-teste",
        )
    )

    assert (
        resultado["transport"]
        == "fake"
    )

    assert (
        resultado["accepted"]
        is True
    )

    assert (
        "token"
        not in resultado
    )


def test_url_reset_aponta_para_frontend(
    monkeypatch,
):
    monkeypatch.setattr(
        email_service.settings,
        "frontend_base_url",
        "http://127.0.0.1:5500/frontend",
    )

    url = (
        email_service
        .montar_url_redefinicao_senha(
            "abc 123"
        )
    )

    assert (
        url
        == (
            "http://127.0.0.1:5500/frontend/"
            "redefinir-senha.html"
            "?token=abc%20123"
        )
    )


def test_resend_exige_api_key(
    monkeypatch,
):
    monkeypatch.setattr(
        email_service.settings,
        "email_transport_mode",
        "resend",
    )

    monkeypatch.setattr(
        email_service.settings,
        "resend_api_key",
        None,
    )

    monkeypatch.setattr(
        email_service.settings,
        "password_reset_email_from",
        "BitsAgenda <no-reply@example.com>",
    )

    with pytest.raises(
        email_service.ErroTransporteEmail,
        match="RESEND_API_KEY",
    ):
        (
            email_service
            .enviar_email_recuperacao_senha(
                email_destino=
                    "gestor@example.com",

                token=
                    "token-teste",
            )
        )


def test_resend_exige_remetente(
    monkeypatch,
):
    monkeypatch.setattr(
        email_service.settings,
        "email_transport_mode",
        "resend",
    )

    monkeypatch.setattr(
        email_service.settings,
        "resend_api_key",
        "re_teste",
    )

    monkeypatch.setattr(
        email_service.settings,
        "password_reset_email_from",
        "",
    )

    with pytest.raises(
        email_service.ErroTransporteEmail,
        match="PASSWORD_RESET_EMAIL_FROM",
    ):
        (
            email_service
            .enviar_email_recuperacao_senha(
                email_destino=
                    "gestor@example.com",

                token=
                    "token-teste",
            )
        )


def test_resend_envia_link_sem_expor_token_no_retorno(
    monkeypatch,
):
    monkeypatch.setattr(
        email_service.settings,
        "email_transport_mode",
        "resend",
    )

    monkeypatch.setattr(
        email_service.settings,
        "resend_api_key",
        "re_teste",
    )

    monkeypatch.setattr(
        email_service.settings,
        "password_reset_email_from",
        (
            "BitsAgenda "
            "<no-reply@example.com>"
        ),
    )

    monkeypatch.setattr(
        email_service.settings,
        "frontend_base_url",
        "https://app.example.com",
    )

    monkeypatch.setattr(
        email_service.settings,
        "email_http_timeout_seconds",
        9,
    )

    chamada = {}

    def post_fake(
        url,
        *,
        headers,
        json,
        timeout,
    ):
        chamada["url"] = url
        chamada["headers"] = headers
        chamada["json"] = json
        chamada["timeout"] = timeout

        return RespostaFake(
            ok=True,
            dados={
                "id":
                    "email_123",
            },
        )

    monkeypatch.setattr(
        email_service.requests,
        "post",
        post_fake,
    )

    resultado = (
        email_service
        .enviar_email_recuperacao_senha(
            email_destino=
                "gestor@example.com",

            token=
                "token-secreto-teste",
        )
    )

    assert (
        chamada["url"]
        == email_service.RESEND_EMAILS_URL
    )

    assert (
        chamada["headers"][
            "Authorization"
        ]
        == "Bearer re_teste"
    )

    assert (
        chamada["json"]["to"]
        == [
            "gestor@example.com",
        ]
    )

    assert (
        "https://app.example.com/"
        "redefinir-senha.html"
        "?token=token-secreto-teste"
        in chamada["json"]["html"]
    )

    assert chamada["timeout"] == 9

    assert (
        resultado
        == {
            "transport":
                "resend",

            "accepted":
                True,

            "provider_message_id":
                "email_123",
        }
    )

    assert (
        "token"
        not in resultado
    )


def test_modo_email_invalido_e_rejeitado(
    monkeypatch,
):
    monkeypatch.setattr(
        email_service.settings,
        "email_transport_mode",
        "smtp-magico",
    )

    with pytest.raises(
        email_service.ErroTransporteEmail,
        match="EMAIL_TRANSPORT_MODE",
    ):
        (
            email_service
            .enviar_email_recuperacao_senha(
                email_destino=
                    "gestor@example.com",

                token=
                    "token-teste",
            )
        )
