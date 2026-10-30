"""
Contratos de entrega OTP por template de autenticacao WhatsApp.

Nenhuma requisicao externa e realizada.
"""

import pytest

from services import cliente_otp_delivery_service as servico


def test_payload_utiliza_template_de_autenticacao():
    payload = servico.montar_payload_otp_meta(
        telefone_destino="5581999990001",
        codigo="123456",
        template_name="bitsagenda_login",
        language_code="pt_BR",
    )

    assert payload["messaging_product"] == "whatsapp"
    assert payload["to"] == "5581999990001"
    assert payload["type"] == "template"
    assert payload["template"]["name"] == "bitsagenda_login"
    assert payload["template"]["language"]["code"] == "pt_BR"


def test_payload_inclui_codigo_no_componente_body():
    payload = servico.montar_payload_otp_meta(
        telefone_destino="5581999990001",
        codigo="123456",
        template_name="bitsagenda_login",
        language_code="pt_BR",
    )

    componentes = payload["template"]["components"]

    corpo = next(
        item for item in componentes
        if item["type"] == "body"
    )

    assert corpo["parameters"][0] == {
        "type": "text",
        "text": "123456",
    }


@pytest.mark.parametrize(
    "codigo",
    ["12345", "1234567", "abcdef", "12 456", ""],
)
def test_rejeita_codigos_invalidos(codigo):
    with pytest.raises(ValueError):
        servico.montar_payload_otp_meta(
            telefone_destino="5581999990001",
            codigo=codigo,
            template_name="bitsagenda_login",
            language_code="pt_BR",
        )


@pytest.mark.parametrize(
    "nome",
    ["", "template com espacos", "../segredo"],
)
def test_rejeita_nome_template_invalido(nome):
    with pytest.raises(ValueError):
        servico.montar_payload_otp_meta(
            telefone_destino="5581999990001",
            codigo="123456",
            template_name=nome,
            language_code="pt_BR",
        )


def test_rejeita_numero_destino_vazio():
    with pytest.raises(ValueError):
        servico.montar_payload_otp_meta(
            telefone_destino="",
            codigo="123456",
            template_name="bitsagenda_login",
            language_code="pt_BR",
        )


def test_payload_nao_usa_mensagem_texto_livre():
    payload = servico.montar_payload_otp_meta(
        telefone_destino="5581999990001",
        codigo="123456",
        template_name="bitsagenda_login",
        language_code="pt_BR",
    )

    assert payload["type"] == "template"
    assert "text" not in payload


def test_contrato_possui_funcao_de_envio():
    assert callable(servico.enviar_otp_meta)


def test_servico_nao_possui_fallback_fake():
    assert not hasattr(servico, "enviar_otp_fake")

def test_payload_otp_possui_botao_copiar_codigo():
    payload = servico.montar_payload_otp_meta(
        telefone_destino="5581999990001",
        codigo="123456",
        template_name="bitsagenda_login",
        language_code="pt_BR",
    )

    componentes = payload["template"]["components"]

    botoes = [
        item for item in componentes
        if item.get("type") == "button"
    ]

    assert len(botoes) == 1

    botao = botoes[0]

    assert botao["sub_type"] == "url"
    assert botao["index"] == "0"
    assert botao["parameters"] == [
        {
            "type": "text",
            "text": "123456",
        }
    ]


def test_botao_copiar_utiliza_mesmo_codigo_do_body():
    payload = servico.montar_payload_otp_meta(
        telefone_destino="5581999990001",
        codigo="654321",
        template_name="bitsagenda_login",
        language_code="pt_BR",
    )

    componentes = payload["template"]["components"]

    corpo = next(
        item for item in componentes
        if item["type"] == "body"
    )

    botao = next(
        item for item in componentes
        if item["type"] == "button"
    )

    assert (
        corpo["parameters"][0]["text"]
        == botao["parameters"][0]["text"]
        == "654321"
    )


def test_payload_otp_possui_apenas_um_botao():
    payload = servico.montar_payload_otp_meta(
        telefone_destino="5581999990001",
        codigo="123456",
        template_name="bitsagenda_login",
        language_code="pt_BR",
    )

    componentes = payload["template"]["components"]

    assert len(componentes) == 2
    assert [item["type"] for item in componentes] == [
        "body",
        "button",
    ]
