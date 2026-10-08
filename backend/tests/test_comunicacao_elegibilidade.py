from types import SimpleNamespace

from routers.aviso_router import (
    audiencia_elegivel_para_aviso,
)


def aviso(segmentacao):
    return SimpleNamespace(
        segmentacao_audiencia=segmentacao,
    )


def audiencia(
    status="ativo",
    aceita_produto=True,
):
    return SimpleNamespace(
        status=status,
        aceita_comunicacoes_produto=aceita_produto,
    )


def test_sem_segmentacao_nao_exige_audiencia():
    assert audiencia_elegivel_para_aviso(
        aviso("sem_segmentacao"),
        None,
    ) is True


def test_segmentacao_vazia_preserva_comportamento_legado():
    assert audiencia_elegivel_para_aviso(
        aviso(None),
        None,
    ) is True


def test_produto_exige_audiencia():
    assert audiencia_elegivel_para_aviso(
        aviso("produto"),
        None,
    ) is False


def test_produto_exige_status_ativo():
    assert audiencia_elegivel_para_aviso(
        aviso("produto"),
        audiencia(
            status="pendente",
            aceita_produto=True,
        ),
    ) is False

    assert audiencia_elegivel_para_aviso(
        aviso("produto"),
        audiencia(
            status="revogado",
            aceita_produto=True,
        ),
    ) is False


def test_produto_exige_consentimento_de_produto():
    assert audiencia_elegivel_para_aviso(
        aviso("produto"),
        audiencia(
            status="ativo",
            aceita_produto=False,
        ),
    ) is False


def test_produto_e_elegivel_com_consentimento_ativo():
    assert audiencia_elegivel_para_aviso(
        aviso("produto"),
        audiencia(
            status="ativo",
            aceita_produto=True,
        ),
    ) is True


def test_segmentacao_desconhecida_falha_fechada():
    assert audiencia_elegivel_para_aviso(
        aviso("segmento_invalido"),
        audiencia(),
    ) is False
