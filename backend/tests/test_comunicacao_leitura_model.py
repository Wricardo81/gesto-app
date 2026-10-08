from sqlalchemy import inspect

import models


def test_aviso_lido_tenant_possui_tabela_propria():
    assert (
        models.AvisoLidoTenant.__tablename__
        == "avisos_lidos_tenant"
    )


def test_aviso_lido_tenant_possui_campos_esperados():
    tabela = models.AvisoLidoTenant.__table__

    assert "id" in tabela.c
    assert "aviso_id" in tabela.c
    assert "tenant_slug" in tabela.c
    assert "lido_em" in tabela.c


def test_aviso_lido_tenant_exige_aviso_e_tenant():
    tabela = models.AvisoLidoTenant.__table__

    assert tabela.c.aviso_id.nullable is False
    assert tabela.c.tenant_slug.nullable is False
    assert tabela.c.lido_em.nullable is False


def test_aviso_lido_tenant_tem_fk_para_aviso():
    tabela = models.AvisoLidoTenant.__table__

    fks = list(
        tabela.c.aviso_id.foreign_keys
    )

    assert len(fks) == 1

    fk = fks[0]

    assert (
        fk.target_fullname
        == "avisos_plataforma.id"
    )

    assert fk.ondelete == "CASCADE"


def test_aviso_lido_tenant_tem_unicidade_por_tenant():
    tabela = models.AvisoLidoTenant.__table__

    constraints = [
        item
        for item in tabela.constraints
        if item.__class__.__name__
        == "UniqueConstraint"
    ]

    nomes = {
        item.name
        for item in constraints
    }

    assert (
        "uq_aviso_lido_tenant"
        in nomes
    )

    constraint = next(
        item
        for item in constraints
        if item.name
        == "uq_aviso_lido_tenant"
    )

    colunas = [
        coluna.name
        for coluna in constraint.columns
    ]

    assert colunas == [
        "aviso_id",
        "tenant_slug",
    ]


def test_aviso_lido_tenant_possui_indices_de_busca():
    tabela = models.AvisoLidoTenant.__table__

    indexadas = {
        coluna.name
        for coluna in tabela.c
        if coluna.index
    }

    assert "aviso_id" in indexadas
    assert "tenant_slug" in indexadas


def test_leitura_e_dispensa_sao_entidades_distintas():
    assert (
        models.AvisoLidoTenant.__tablename__
        != models.AvisoDispensadoTenant.__tablename__
    )

    assert hasattr(
        models.AvisoLidoTenant,
        "lido_em",
    )

    assert hasattr(
        models.AvisoDispensadoTenant,
        "dispensado_em",
    )
