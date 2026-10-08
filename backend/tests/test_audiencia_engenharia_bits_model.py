from sqlalchemy import inspect

import models


def test_model_audiencia_engenharia_bits_possui_tabela_propria():
    assert (
        models.AudienciaEngenhariaBits.__tablename__
        == "audiencia_engenharia_bits"
    )


def test_audiencia_e_vinculada_um_para_um_ao_tenant():
    tabela = models.AudienciaEngenhariaBits.__table__

    uniques = {
        tuple(constraint.columns.keys())
        for constraint in tabela.constraints
        if constraint.__class__.__name__ == "UniqueConstraint"
    }

    assert ("barbearia_id",) in uniques

    fk = next(
        iter(
            tabela.c.barbearia_id.foreign_keys
        )
    )

    assert fk.target_fullname == "barbearias.id"
    assert fk.ondelete == "CASCADE"


def test_consentimentos_iniciam_desativados():
    model = models.AudienciaEngenhariaBits()

    assert model.aceita_email is None
    assert model.aceita_whatsapp is None
    assert model.aceita_comunicacoes_produto is None

    assert (
        models.AudienciaEngenhariaBits
        .__table__
        .c.aceita_email
        .default.arg
        is False
    )

    assert (
        models.AudienciaEngenhariaBits
        .__table__
        .c.aceita_whatsapp
        .default.arg
        is False
    )

    assert (
        models.AudienciaEngenhariaBits
        .__table__
        .c.aceita_comunicacoes_produto
        .default.arg
        is False
    )


def test_audiencia_possui_dados_de_contato_e_consentimento():
    colunas = {
        coluna.name
        for coluna in inspect(
            models.AudienciaEngenhariaBits
        ).columns
    }

    esperadas = {
        "id",
        "barbearia_id",
        "email",
        "whatsapp",
        "aceita_email",
        "aceita_whatsapp",
        "aceita_comunicacoes_produto",
        "origem",
        "status",
        "consentido_em",
        "revogado_em",
        "criado_em",
        "atualizado_em",
    }

    assert esperadas <= colunas


def test_audiencia_tem_status_controlados():
    constraints = {
        constraint.name
        for constraint in (
            models.AudienciaEngenhariaBits
            .__table__
            .constraints
        )
    }

    assert (
        "ck_audiencia_engenharia_bits_status"
        in constraints
    )
