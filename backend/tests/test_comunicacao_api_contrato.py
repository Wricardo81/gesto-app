from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers.aviso_router import (
    CriacaoAvisoPlataforma,
    criar_aviso_saas,
    normalizar_prioridade_aviso,
    normalizar_segmentacao_audiencia,
)


def payload_minimo(**extras):
    dados = {
        "titulo": "Nova funcionalidade",
        "mensagem": "Temos uma novidade no BitsAgenda.",
    }

    dados.update(extras)

    return CriacaoAvisoPlataforma(**dados)


def test_schema_preserva_defaults_retrocompativeis():
    dados = payload_minimo()

    assert dados.prioridade == "normal"
    assert (
        dados.segmentacao_audiencia
        == "sem_segmentacao"
    )


def test_normaliza_prioridades_validas():
    assert (
        normalizar_prioridade_aviso(" NORMAL ")
        == "normal"
    )

    assert (
        normalizar_prioridade_aviso("Alta")
        == "alta"
    )

    assert (
        normalizar_prioridade_aviso("CRITICA")
        == "critica"
    )


def test_prioridade_invalida_retorna_422():
    with pytest.raises(HTTPException) as erro:
        normalizar_prioridade_aviso(
            "imediata"
        )

    assert erro.value.status_code == 422


def test_normaliza_segmentacoes_validas():
    assert (
        normalizar_segmentacao_audiencia(
            " SEM_SEGMENTACAO "
        )
        == "sem_segmentacao"
    )

    assert (
        normalizar_segmentacao_audiencia(
            "Produto"
        )
        == "produto"
    )


def test_segmentacao_invalida_retorna_422():
    with pytest.raises(HTTPException) as erro:
        normalizar_segmentacao_audiencia(
            "marketing_total"
        )

    assert erro.value.status_code == 422


def test_criacao_persiste_prioridade_e_segmentacao():
    db = MagicMock()

    def aplicar_refresh(aviso):
        aviso.id = 123

    db.refresh.side_effect = aplicar_refresh

    dados = payload_minimo(
        tipo="ATUALIZACAO",
        prioridade=" ALTA ",
        segmentacao_audiencia=" Produto ",
        global_para_todos=True,
    )

    resposta = criar_aviso_saas(
        dados=dados,
        db=db,
        _usuario_admin="saas-admin",
    )

    db.add.assert_called_once()

    aviso = db.add.call_args.args[0]

    assert aviso.tipo == "atualizacao"
    assert aviso.prioridade == "alta"
    assert (
        aviso.segmentacao_audiencia
        == "produto"
    )

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(
        aviso
    )

    assert (
        resposta["aviso"]["prioridade"]
        == "alta"
    )

    assert (
        resposta["aviso"][
            "segmentacao_audiencia"
        ]
        == "produto"
    )


def test_criacao_legada_usa_defaults_novos():
    db = MagicMock()

    def aplicar_refresh(aviso):
        aviso.id = 456

    db.refresh.side_effect = aplicar_refresh

    dados = payload_minimo()

    resposta = criar_aviso_saas(
        dados=dados,
        db=db,
        _usuario_admin="saas-admin",
    )

    aviso = db.add.call_args.args[0]

    assert aviso.prioridade == "normal"

    assert (
        aviso.segmentacao_audiencia
        == "sem_segmentacao"
    )

    assert (
        resposta["aviso"]["prioridade"]
        == "normal"
    )

    assert (
        resposta["aviso"][
            "segmentacao_audiencia"
        ]
        == "sem_segmentacao"
    )
