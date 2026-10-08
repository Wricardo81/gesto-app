import models


def test_audiencia_possui_origem_do_consentimento():
    tabela = models.AudienciaEngenhariaBits.__table__

    assert (
        "consentimento_origem"
        in tabela.c
    )


def test_origem_consentimento_e_independente_da_origem_cadastral():
    tabela = models.AudienciaEngenhariaBits.__table__

    assert "origem" in tabela.c
    assert "consentimento_origem" in tabela.c

    assert (
        tabela.c.origem
        is not tabela.c.consentimento_origem
    )


def test_origem_consentimento_pode_ficar_vazia_sem_autorizacao():
    coluna = (
        models.AudienciaEngenhariaBits
        .__table__
        .c
        .consentimento_origem
    )

    assert coluna.nullable is True


def test_origem_consentimento_possui_indice():
    coluna = (
        models.AudienciaEngenhariaBits
        .__table__
        .c
        .consentimento_origem
    )

    assert coluna.index is True
