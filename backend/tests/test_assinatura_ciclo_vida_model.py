from pathlib import Path

import models


ROOT = Path(__file__).resolve().parents[2]

MIGRATION = (
    ROOT
    / "backend"
    / "migrations"
    / "versions"
    / "d4b8f12a6c31_cria_historico_ciclo_vida_assinatura.py"
).read_text(
    encoding="utf-8"
)


def test_modelo_evento_ciclo_vida_existe():
    modelo = models.EventoCicloVidaAssinatura

    assert (
        modelo.__tablename__
        == "eventos_ciclo_vida_assinatura"
    )


def test_modelo_possui_identificacao_do_tenant():
    tabela = (
        models.EventoCicloVidaAssinatura.__table__
    )

    assert "barbearia_id" in tabela.c
    assert "tenant_slug" in tabela.c
    assert tabela.c.barbearia_id.nullable is False
    assert tabela.c.tenant_slug.nullable is False


def test_modelo_possui_tipo_origem_e_timestamp():
    tabela = (
        models.EventoCicloVidaAssinatura.__table__
    )

    assert "tipo_evento" in tabela.c
    assert "origem" in tabela.c
    assert "ocorrido_em" in tabela.c

    assert tabela.c.tipo_evento.nullable is False
    assert tabela.c.origem.nullable is False
    assert tabela.c.ocorrido_em.nullable is False


def test_modelo_guarda_estado_anterior_e_novo():
    tabela = (
        models.EventoCicloVidaAssinatura.__table__
    )

    campos = {
        "status_assinatura_anterior",
        "status_assinatura_novo",
        "status_pagamento_anterior",
        "status_pagamento_novo",
        "plano_codigo_anterior",
        "plano_codigo_novo",
        "plano_periodicidade_anterior",
        "plano_periodicidade_novo",
        "plano_ativo_anterior",
        "plano_ativo_novo",
        "valor_mensal_anterior",
        "valor_mensal_novo",
    }

    assert campos.issubset(
        set(tabela.c.keys())
    )


def test_modelo_possui_referencia_e_detalhes():
    tabela = (
        models.EventoCicloVidaAssinatura.__table__
    )

    assert "referencia_externa" in tabela.c
    assert "detalhes" in tabela.c


def test_fk_remove_eventos_com_tenant():
    tabela = (
        models.EventoCicloVidaAssinatura.__table__
    )

    fks = list(
        tabela.c.barbearia_id.foreign_keys
    )

    assert len(fks) == 1
    assert (
        fks[0].target_fullname
        == "barbearias.id"
    )
    assert fks[0].ondelete == "CASCADE"


def test_migration_encadeada_no_head_anterior():
    assert (
        'revision = "d4b8f12a6c31"'
        in MIGRATION
    )

    assert (
        'down_revision = "c3a7e91d5f42"'
        in MIGRATION
    )


def test_migration_cria_e_remove_tabela():
    assert (
        '"eventos_ciclo_vida_assinatura"'
        in MIGRATION
    )

    assert "op.create_table(" in MIGRATION
    assert "op.drop_table(" in MIGRATION
