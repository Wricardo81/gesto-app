from datetime import date, datetime
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from scripts import (
    executar_notificacoes_whatsapp
    as executor,
)

from services import (
    lembrete_whatsapp_service
    as lembretes,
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


def criar_agendamento_fake(
    *,
    telefone="81999998888",
):
    return SimpleNamespace(
        id=123,
        data=date(
            2026,
            9,
            29,
        ),
        horario="12:00",
        barbearia_slug="tenant-teste",
        telefone_cliente=telefone,
        cliente_nome="Ricardo",
        servico="Corte",
        profissional="Carlos",
    )


def preparar_elegivel(
    monkeypatch,
    *,
    telefone="81999998888",
    existente=None,
):
    agendamento = criar_agendamento_fake(
        telefone=telefone
    )

    monkeypatch.setattr(
        lembretes,
        "listar_agendamentos_candidatos",
        lambda db, agora: [
            agendamento
        ],
    )

    monkeypatch.setattr(
        lembretes,
        "dentro_da_janela_24h",
        lambda **kwargs:
            True,
    )

    monkeypatch.setattr(
        lembretes,
        "tenant_permite_lembretes",
        lambda db, tenant_slug:
            True,
    )

    monkeypatch.setattr(
        lembretes,
        "obter_integracao_whatsapp_ativa",
        lambda db, tenant_slug:
            SimpleNamespace(
                phone_number_id=
                    "phone_123"
            ),
    )

    monkeypatch.setattr(
        lembretes
        .whatsapp_outbox_service,
        "buscar_mensagem_outbox",
        lambda *args, **kwargs:
            existente,
    )

    return agendamento


def test_dry_run_nao_cria_outbox(
    monkeypatch,
):
    preparar_elegivel(
        monkeypatch
    )

    chamadas = {
        "criacao": 0,
    }

    def proibido(
        *args,
        **kwargs,
    ):
        chamadas["criacao"] += 1

        raise AssertionError(
            "Dry-run tentou criar outbox."
        )

    monkeypatch.setattr(
        lembretes
        .whatsapp_outbox_service,
        "criar_ou_obter_mensagem_outbox",
        proibido,
    )

    resultado = (
        lembretes
        .enfileirar_lembretes_24h(
            fabrica_sessao(),
            agora=datetime(
                2026,
                9,
                28,
                12,
                0,
            ),
            simular=True,
        )
    )

    assert chamadas["criacao"] == 0

    assert resultado["simulacao"] is True
    assert resultado["candidatos"] == 1
    assert resultado["processados"] == 1
    assert resultado["elegiveis"] == 1
    assert resultado["enfileirados"] == 0
    assert resultado["ignorados"] == 0
    assert resultado["falhas"] == 0


def test_dry_run_informa_dados_incompletos(
    monkeypatch,
):
    preparar_elegivel(
        monkeypatch,
        telefone="",
    )

    resultado = (
        lembretes
        .enfileirar_lembretes_24h(
            fabrica_sessao(),
            agora=datetime(
                2026,
                9,
                28,
                12,
                0,
            ),
            simular=True,
        )
    )

    assert resultado["elegiveis"] == 0
    assert resultado["ignorados"] == 1

    assert (
        resultado[
            "ignorados_por_motivo"
        ][
            "dados_incompletos"
        ]
        == 1
    )


def test_dry_run_informa_idempotencia(
    monkeypatch,
):
    preparar_elegivel(
        monkeypatch,
        existente=
            SimpleNamespace(
                id=999
            ),
    )

    resultado = (
        lembretes
        .enfileirar_lembretes_24h(
            fabrica_sessao(),
            agora=datetime(
                2026,
                9,
                28,
                12,
                0,
            ),
            simular=True,
        )
    )

    assert resultado["elegiveis"] == 0
    assert resultado["ignorados"] == 1

    assert (
        resultado[
            "ignorados_por_motivo"
        ][
            "ja_enfileirado"
        ]
        == 1
    )


def test_orquestrador_dry_run_nao_processa_outbox(
    monkeypatch,
):
    chamadas = {
        "simular":
            None,

        "outbox":
            0,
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
        chamadas["simular"] = simular

        return {
            "simulacao":
                simular,

            "candidatos":
                1,

            "elegiveis":
                1,

            "enfileirados":
                0,
        }

    monkeypatch.setattr(
        executor
        .lembrete_whatsapp_service,
        "enfileirar_lembretes_24h",
        fake_lembretes,
    )

    def outbox_proibida(
        **kwargs,
    ):
        chamadas["outbox"] += 1

        raise AssertionError(
            "Dry-run tentou processar outbox."
        )

    monkeypatch.setattr(
        executor.outbox_executor,
        "executar_outbox_whatsapp",
        outbox_proibida,
    )

    resultado = (
        executor
        .executar_ciclo_notificacoes(
            simular=True,
            session_factory=
                fabrica_sessao,
        )
    )

    assert chamadas["simular"] is True
    assert chamadas["outbox"] == 0

    assert resultado["simulacao"] is True

    assert (
        resultado["processou_outbox"]
        is False
    )

    assert resultado["outbox"] is None


def test_simulacao_e_processamento_sao_incompativeis(
    monkeypatch,
):
    monkeypatch.setattr(
        executor.settings,
        "whatsapp_transport_mode",
        "fake",
    )

    with pytest.raises(
        HTTPException
    ) as exc:
        (
            executor
            .executar_ciclo_notificacoes(
                simular=True,
                processar_outbox=True,
                session_factory=
                    fabrica_sessao,
            )
        )

    assert (
        exc.value.status_code
        == 422
    )
