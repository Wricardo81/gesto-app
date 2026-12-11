
from datetime import datetime, timedelta, timezone

from cliente_final_retencao_comprovantes_rascunho_629 import (
    MARGEM_MINIMA_629,
    elegivel_para_limpeza_629,
)
from cliente_final_schema_rascunho_616 import (
    comprovantes_616,
    consentimentos_616,
)
from cliente_final_uso_unico_rascunho_608 import usos_608


BASE = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
EXPIRA = BASE + timedelta(minutes=5)


def avaliar(**alteracoes):
    dados = {
        "expira_em": EXPIRA,
        "consumido_em": BASE,
        "agora": EXPIRA + timedelta(days=2),
        "limpeza_habilitada": False,
    }
    dados.update(alteracoes)
    return elegivel_para_limpeza_629(**dados)


def test_629_limpeza_desabilitada_por_padrao():
    assert avaliar() is False
    assert avaliar(limpeza_habilitada=1) is False
    assert avaliar(limpeza_habilitada="true") is False


def test_629_nao_limpar_antes_da_margem():
    assert avaliar(
        limpeza_habilitada=True,
        agora=EXPIRA - timedelta(seconds=1),
    ) is False

    assert avaliar(
        limpeza_habilitada=True,
        agora=EXPIRA,
    ) is False

    assert avaliar(
        limpeza_habilitada=True,
        agora=EXPIRA + timedelta(hours=23),
    ) is False

    assert avaliar(
        limpeza_habilitada=True,
        margem=timedelta(hours=1),
    ) is False

    assert MARGEM_MINIMA_629 == timedelta(hours=24)


def test_629_datas_invalidas_falham_fechado():
    for alteracoes in (
        {"expira_em": None},
        {"consumido_em": None},
        {"agora": None},
        {"expira_em": EXPIRA.replace(tzinfo=None)},
        {"consumido_em": BASE.replace(tzinfo=None)},
        {"agora": BASE.replace(tzinfo=None)},
        {"consumido_em": EXPIRA + timedelta(seconds=1)},
    ):
        assert avaliar(
            limpeza_habilitada=True,
            **alteracoes,
        ) is False


def test_629_elegibilidade_nao_remove_historico():
    assert avaliar(
        limpeza_habilitada=True,
        agora=EXPIRA + timedelta(days=2),
    ) is True

    assert "expira_em" in comprovantes_616.c
    assert "consumido_em" in comprovantes_616.c

    # O schema legado ainda nao possui dados para limpeza.
    assert "expira_em" not in usos_608.c
    assert "consumido_em" not in usos_608.c

    # Consentimento pertence a tabela independente.
    assert (
        consentimentos_616.name
        != comprovantes_616.name
    )
