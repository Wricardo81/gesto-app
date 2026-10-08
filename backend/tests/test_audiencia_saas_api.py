from datetime import datetime
from types import SimpleNamespace
from unittest.mock import MagicMock

from routers.saas_router import (
    aplicar_decisao_consentimento_audiencia,
    serializar_audiencia_engenharia_bits_saas,
)


def criar_audiencia(**sobrescritas):
    dados = {
        "email": "dono@empresa.com",
        "whatsapp": "81999990000",
        "aceita_email": False,
        "aceita_whatsapp": False,
        "aceita_comunicacoes_produto": False,
        "origem": "cadastro_publico",
        "consentimento_origem": None,
        "status": "pendente",
        "consentido_em": None,
        "revogado_em": None,
    }

    dados.update(sobrescritas)

    return SimpleNamespace(**dados)


def criar_empresa():
    return SimpleNamespace(
        id=15,
        slug="empresa-teste",
        nome="Empresa Teste",
        email="DONO@EMPRESA.COM",
        whatsapp_comercial="81999990000",
        telefone="81911112222",
    )


def test_serializador_empresa_sem_audiencia_fica_pendente():
    empresa = criar_empresa()

    resultado = (
        serializar_audiencia_engenharia_bits_saas(
            empresa,
            None,
        )
    )

    assert resultado["barbearia_id"] == 15
    assert resultado["tenant_slug"] == "empresa-teste"

    assert resultado["email"] == "dono@empresa.com"
    assert resultado["whatsapp"] == "81999990000"

    assert resultado["aceita_email"] is False
    assert resultado["aceita_whatsapp"] is False

    assert (
        resultado["aceita_comunicacoes_produto"]
        is False
    )

    assert resultado["status"] == "pendente"
    assert resultado["consentimento_origem"] is None


def test_ativacao_registra_consentimento():
    audiencia = criar_audiencia()

    aplicar_decisao_consentimento_audiencia(
        audiencia,
        aceita_email=True,
        aceita_whatsapp=False,
        aceita_comunicacoes_produto=True,
        consentimento_origem=" Confirmacao_Cliente ",
    )

    assert audiencia.aceita_email is True
    assert audiencia.aceita_whatsapp is False

    assert (
        audiencia.aceita_comunicacoes_produto
        is True
    )

    assert audiencia.status == "ativo"

    assert (
        audiencia.consentimento_origem
        == "confirmacao_cliente"
    )

    assert isinstance(
        audiencia.consentido_em,
        datetime,
    )

    assert audiencia.revogado_em is None


def test_regravacao_ativa_preserva_data_original():
    consentido_em = datetime(
        2026,
        10,
        1,
        12,
        30,
    )

    audiencia = criar_audiencia(
        aceita_email=True,
        status="ativo",
        consentido_em=consentido_em,
    )

    aplicar_decisao_consentimento_audiencia(
        audiencia,
        aceita_email=True,
        aceita_whatsapp=True,
        aceita_comunicacoes_produto=False,
        consentimento_origem="contrato",
    )

    assert audiencia.status == "ativo"

    assert (
        audiencia.consentido_em
        == consentido_em
    )

    assert audiencia.revogado_em is None


def test_revogacao_preserva_historico_do_consentimento():
    consentido_em = datetime(
        2026,
        9,
        20,
        10,
        0,
    )

    audiencia = criar_audiencia(
        aceita_email=True,
        aceita_whatsapp=True,
        aceita_comunicacoes_produto=True,
        status="ativo",
        consentido_em=consentido_em,
    )

    aplicar_decisao_consentimento_audiencia(
        audiencia,
        aceita_email=False,
        aceita_whatsapp=False,
        aceita_comunicacoes_produto=False,
        consentimento_origem="solicitacao_cliente",
    )

    assert audiencia.aceita_email is False
    assert audiencia.aceita_whatsapp is False

    assert (
        audiencia.aceita_comunicacoes_produto
        is False
    )

    assert audiencia.status == "revogado"

    assert (
        audiencia.consentido_em
        == consentido_em
    )

    assert isinstance(
        audiencia.revogado_em,
        datetime,
    )

    assert (
        audiencia.consentimento_origem
        == "solicitacao_cliente"
    )


def test_revogacao_repetida_preserva_timestamp():
    revogado_em = datetime(
        2026,
        10,
        2,
        9,
        15,
    )

    audiencia = criar_audiencia(
        status="revogado",
        revogado_em=revogado_em,
    )

    aplicar_decisao_consentimento_audiencia(
        audiencia,
        aceita_email=False,
        aceita_whatsapp=False,
        aceita_comunicacoes_produto=False,
        consentimento_origem="solicitacao_cliente",
    )

    assert audiencia.revogado_em == revogado_em
