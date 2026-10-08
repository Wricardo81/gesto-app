from sqlalchemy import CheckConstraint

import models


def obter_checks_aviso():
    return {
        constraint.name: str(constraint.sqltext)
        for constraint
        in models.AvisoPlataforma.__table__.constraints
        if isinstance(constraint, CheckConstraint)
    }


def test_aviso_possui_prioridade():
    coluna = (
        models.AvisoPlataforma
        .__table__
        .c
        .prioridade
    )

    assert coluna.nullable is False
    assert coluna.index is True
    assert coluna.default is not None
    assert coluna.default.arg == "normal"


def test_aviso_possui_segmentacao_audiencia():
    coluna = (
        models.AvisoPlataforma
        .__table__
        .c
        .segmentacao_audiencia
    )

    assert coluna.nullable is False
    assert coluna.index is True
    assert coluna.default is not None

    assert (
        coluna.default.arg
        == "sem_segmentacao"
    )


def test_prioridades_validas_estao_restritas():
    checks = obter_checks_aviso()

    assert (
        "ck_avisos_plataforma_prioridade"
        in checks
    )

    expressao = checks[
        "ck_avisos_plataforma_prioridade"
    ]

    assert "'normal'" in expressao
    assert "'alta'" in expressao
    assert "'critica'" in expressao


def test_segmentacoes_validas_estao_restritas():
    checks = obter_checks_aviso()

    assert (
        "ck_avisos_plataforma_segmentacao_audiencia"
        in checks
    )

    expressao = checks[
        "ck_avisos_plataforma_segmentacao_audiencia"
    ]

    assert "'sem_segmentacao'" in expressao
    assert "'produto'" in expressao


def test_aviso_antigo_mantem_comportamento_padrao():
    aviso = models.AvisoPlataforma(
        titulo="Aviso legado",
        mensagem="Mensagem existente",
        tipo="info",
    )

    assert aviso.prioridade is None
    assert aviso.segmentacao_audiencia is None

    prioridade_default = (
        models.AvisoPlataforma
        .__table__
        .c
        .prioridade
        .default
        .arg
    )

    segmentacao_default = (
        models.AvisoPlataforma
        .__table__
        .c
        .segmentacao_audiencia
        .default
        .arg
    )

    assert prioridade_default == "normal"

    assert (
        segmentacao_default
        == "sem_segmentacao"
    )
