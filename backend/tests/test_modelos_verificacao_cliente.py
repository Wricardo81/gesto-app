"""
Contrato dos modelos de verificacao de clientes.

A persistencia sera testada futuramente em
SQLite exclusivamente em memoria.
"""

import models


def test_modelo_desafio_possui_campos_obrigatorios():
    assert hasattr(models, "DesafioVerificacaoCliente"), (
        "Modelo DesafioVerificacaoCliente nao implementado."
    )

    modelo = models.DesafioVerificacaoCliente

    esperados = {
        "id",
        "barbearia_slug",
        "telefone_cliente",
        "desafio_id",
        "codigo_hash",
        "criado_em",
        "expira_em",
        "tentativas",
        "usado_em",
        "bloqueado_em",
    }

    existentes = set(modelo.__table__.columns.keys())

    assert esperados <= existentes


def test_modelo_sessao_possui_campos_obrigatorios():
    assert hasattr(models, "SessaoVerificadaCliente"), (
        "Modelo SessaoVerificadaCliente nao implementado."
    )

    modelo = models.SessaoVerificadaCliente

    esperados = {
        "id",
        "barbearia_slug",
        "telefone_cliente",
        "token_hash",
        "criado_em",
        "expira_em",
        "revogado_em",
    }

    existentes = set(modelo.__table__.columns.keys())

    assert esperados <= existentes


def test_modelos_possuem_nomes_de_tabelas_independentes():
    assert hasattr(models, "DesafioVerificacaoCliente")
    assert hasattr(models, "SessaoVerificadaCliente")

    desafio = models.DesafioVerificacaoCliente
    sessao = models.SessaoVerificadaCliente

    assert (
        desafio.__tablename__
        == "desafios_verificacao_cliente"
    )

    assert (
        sessao.__tablename__
        == "sessoes_verificadas_cliente"
    )

    assert desafio.__tablename__ != sessao.__tablename__


def test_campos_criticos_nao_aceitam_null():
    assert hasattr(models, "DesafioVerificacaoCliente")
    assert hasattr(models, "SessaoVerificadaCliente")

    desafio = models.DesafioVerificacaoCliente.__table__
    sessao = models.SessaoVerificadaCliente.__table__

    for nome in (
        "barbearia_slug",
        "telefone_cliente",
        "desafio_id",
        "codigo_hash",
        "expira_em",
        "tentativas",
    ):
        assert desafio.c[nome].nullable is False

    for nome in (
        "barbearia_slug",
        "telefone_cliente",
        "token_hash",
        "expira_em",
    ):
        assert sessao.c[nome].nullable is False
