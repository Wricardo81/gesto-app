from fastapi import HTTPException

from scripts import (
    executar_notificacoes_whatsapp
    as executor,
)


class SessaoFake:
    def __init__(self):
        self.rollback_chamado = False
        self.close_chamado = False

    def rollback(self):
        self.rollback_chamado = True

    def close(self):
        self.close_chamado = True


def fabrica_sessao():
    return SessaoFake()


def test_padrao_somente_enfileira(
    monkeypatch,
):
    chamadas = {
        "lembretes": 0,
        "outbox": 0,
    }

    def fake_lembretes(
        db,
        *,
        agora=None,
        simular=False,
    ):
        chamadas["lembretes"] += 1

        return {
            "candidatos": 1,
            "enfileirados": 1,
        }

    def fake_outbox(**kwargs):
        chamadas["outbox"] += 1

        return {
            "status_operacional":
                "healthy",
        }

    monkeypatch.setattr(
        executor
        .lembrete_whatsapp_service,
        "enfileirar_lembretes_24h",
        fake_lembretes,
    )

    monkeypatch.setattr(
        executor.outbox_executor,
        "executar_outbox_whatsapp",
        fake_outbox,
    )

    monkeypatch.setattr(
        executor.settings,
        "whatsapp_transport_mode",
        "fake",
    )

    resultado = (
        executor
        .executar_ciclo_notificacoes(
            session_factory=
                fabrica_sessao,
        )
    )

    assert chamadas == {
        "lembretes": 1,
        "outbox": 0,
    }

    assert (
        resultado["processou_outbox"]
        is False
    )

    assert resultado["outbox"] is None

    assert (
        resultado["status_operacional"]
        == "healthy"
    )


def test_processar_outbox_exige_flag_explicita(
    monkeypatch,
):
    chamadas = {
        "validacao": 0,
        "outbox": 0,
    }

    monkeypatch.setattr(
        executor.settings,
        "whatsapp_transport_mode",
        "fake",
    )

    monkeypatch.setattr(
        executor
        .lembrete_whatsapp_service,
        "enfileirar_lembretes_24h",
        lambda db, agora=None, simular=False: {
            "enfileirados": 1,
        },
    )

    def fake_validacao(
        *,
        permitir_meta=False,
    ):
        chamadas["validacao"] += 1
        return "fake"

    def fake_outbox(**kwargs):
        chamadas["outbox"] += 1

        return {
            "status_operacional":
                "healthy",

            "selecionadas":
                1,

            "enviadas":
                1,

            "falhas":
                0,
        }

    monkeypatch.setattr(
        executor.outbox_executor,
        "validar_modo_transporte_executor",
        fake_validacao,
    )

    monkeypatch.setattr(
        executor.outbox_executor,
        "executar_outbox_whatsapp",
        fake_outbox,
    )

    resultado = (
        executor
        .executar_ciclo_notificacoes(
            processar_outbox=True,
            session_factory=
                fabrica_sessao,
            transporte=object(),
        )
    )

    assert chamadas["validacao"] == 1
    assert chamadas["outbox"] == 1

    assert (
        resultado["processou_outbox"]
        is True
    )

    assert (
        resultado["outbox"][
            "enviadas"
        ]
        == 1
    )


def test_status_partial_e_propagado(
    monkeypatch,
):
    monkeypatch.setattr(
        executor.settings,
        "whatsapp_transport_mode",
        "fake",
    )

    monkeypatch.setattr(
        executor
        .lembrete_whatsapp_service,
        "enfileirar_lembretes_24h",
        lambda db, agora=None, simular=False: {
            "enfileirados": 1,
        },
    )

    monkeypatch.setattr(
        executor.outbox_executor,
        "validar_modo_transporte_executor",
        lambda permitir_meta=False:
            "fake",
    )

    monkeypatch.setattr(
        executor.outbox_executor,
        "executar_outbox_whatsapp",
        lambda **kwargs: {
            "status_operacional":
                "partial",

            "selecionadas":
                1,

            "enviadas":
                0,

            "falhas":
                1,
        },
    )

    resultado = (
        executor
        .executar_ciclo_notificacoes(
            processar_outbox=True,
            session_factory=
                fabrica_sessao,
        )
    )

    assert (
        resultado["status_operacional"]
        == "partial"
    )


def test_meta_bloqueado_antes_de_enfileirar(
    monkeypatch,
):
    chamadas = {
        "lembretes": 0,
    }

    monkeypatch.setattr(
        executor.settings,
        "whatsapp_transport_mode",
        "meta",
    )

    def fake_lembretes(
        db,
        *,
        agora=None,
        simular=False,
    ):
        chamadas["lembretes"] += 1
        return {}

    monkeypatch.setattr(
        executor
        .lembrete_whatsapp_service,
        "enfileirar_lembretes_24h",
        fake_lembretes,
    )

    try:
        (
            executor
            .executar_ciclo_notificacoes(
                processar_outbox=True,
                permitir_meta=False,
                session_factory=
                    fabrica_sessao,
            )
        )

    except HTTPException as erro:
        assert erro.status_code == 503

    else:
        raise AssertionError(
            "Meta deveria estar bloqueado."
        )

    assert chamadas["lembretes"] == 0


def test_meta_sem_processar_outbox_pode_enfileirar(
    monkeypatch,
):
    chamadas = {
        "lembretes": 0,
    }

    monkeypatch.setattr(
        executor.settings,
        "whatsapp_transport_mode",
        "meta",
    )

    def fake_lembretes(
        db,
        *,
        agora=None,
        simular=False,
    ):
        chamadas["lembretes"] += 1

        return {
            "enfileirados": 1,
        }

    monkeypatch.setattr(
        executor
        .lembrete_whatsapp_service,
        "enfileirar_lembretes_24h",
        fake_lembretes,
    )

    resultado = (
        executor
        .executar_ciclo_notificacoes(
            processar_outbox=False,
            session_factory=
                fabrica_sessao,
        )
    )

    assert chamadas["lembretes"] == 1

    assert (
        resultado["processou_outbox"]
        is False
    )

    assert (
        resultado["modo_transporte"]
        == "meta"
    )
