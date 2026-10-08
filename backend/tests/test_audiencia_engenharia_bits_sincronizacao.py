from types import SimpleNamespace
from unittest.mock import MagicMock

import models
from routers.saas_router import (
    obter_whatsapp_audiencia_empresa,
    sincronizar_audiencia_engenharia_bits,
)


def criar_db_mock(audiencia_existente=None):
    db = MagicMock()

    consulta = MagicMock()
    filtro = MagicMock()

    db.query.return_value = consulta
    consulta.filter.return_value = filtro
    filtro.first.return_value = audiencia_existente

    return db


def test_whatsapp_audiencia_prioriza_whatsapp_comercial():
    empresa = SimpleNamespace(
        whatsapp_comercial=" 81999990000 ",
        telefone="81911112222",
    )

    assert (
        obter_whatsapp_audiencia_empresa(empresa)
        == "81999990000"
    )


def test_whatsapp_audiencia_usa_telefone_como_fallback():
    empresa = SimpleNamespace(
        whatsapp_comercial=None,
        telefone=" 81911112222 ",
    )

    assert (
        obter_whatsapp_audiencia_empresa(empresa)
        == "81911112222"
    )


def test_sincronizacao_cria_audiencia_sem_consentimento():
    db = criar_db_mock()

    empresa = SimpleNamespace(
        id=37,
        email=" DONO@EXEMPLO.COM ",
        whatsapp_comercial="81999998888",
        telefone="81999998888",
    )

    audiencia = sincronizar_audiencia_engenharia_bits(
        db,
        empresa,
        origem="cadastro_publico",
    )

    assert isinstance(
        audiencia,
        models.AudienciaEngenhariaBits,
    )

    assert audiencia.barbearia_id == 37
    assert audiencia.email == "dono@exemplo.com"
    assert audiencia.whatsapp == "81999998888"

    assert audiencia.aceita_email is False
    assert audiencia.aceita_whatsapp is False
    assert audiencia.aceita_comunicacoes_produto is False

    assert audiencia.status == "pendente"
    assert audiencia.origem == "cadastro_publico"

    db.add.assert_called_once_with(audiencia)
    db.flush.assert_called_once()


def test_sincronizacao_atualiza_contato_sem_alterar_consentimentos():
    audiencia = SimpleNamespace(
        email="antigo@exemplo.com",
        whatsapp="81900000000",
        aceita_email=True,
        aceita_whatsapp=False,
        aceita_comunicacoes_produto=True,
        status="ativo",
        origem="cadastro_publico",
    )

    db = criar_db_mock(
        audiencia_existente=audiencia
    )

    empresa = SimpleNamespace(
        id=51,
        email="NOVO@EXEMPLO.COM",
        whatsapp_comercial="81988887777",
        telefone="81988887777",
    )

    resultado = sincronizar_audiencia_engenharia_bits(
        db,
        empresa,
        origem="atualizacao_saas_master",
    )

    assert resultado is audiencia

    assert audiencia.email == "novo@exemplo.com"
    assert audiencia.whatsapp == "81988887777"

    assert audiencia.aceita_email is True
    assert audiencia.aceita_whatsapp is False
    assert audiencia.aceita_comunicacoes_produto is True

    assert audiencia.status == "ativo"
    assert audiencia.origem == "cadastro_publico"

    db.add.assert_not_called()
    db.flush.assert_called_once()


def test_sincronizacao_nao_commita_transacao_sozinha():
    db = criar_db_mock()

    empresa = SimpleNamespace(
        id=61,
        email="teste@exemplo.com",
        whatsapp_comercial=None,
        telefone=None,
    )

    sincronizar_audiencia_engenharia_bits(
        db,
        empresa,
    )

    db.commit.assert_not_called()
