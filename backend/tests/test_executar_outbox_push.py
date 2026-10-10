from scripts import executar_outbox_push


class SessaoFake:
    def __init__(self):
        self.rollback_chamado = False
        self.close_chamado = False

    def rollback(self):
        self.rollback_chamado = True

    def close(self):
        self.close_chamado = True


def test_executor_sem_eventos_retorna_healthy(
    monkeypatch,
):
    db = SessaoFake()

    def session_factory():
        return db

    monkeypatch.setattr(
        executar_outbox_push
        .push_outbox_service,
        "processar_lote_outbox",
        lambda db_recebido, entregador, limite: {
            "selecionadas": 0,
            "enviadas": 0,
            "falhas": 0,
            "envios": [],
            "erros": [],
        },
    )

    resultado = (
        executar_outbox_push
        .executar_outbox_push(
            limite=25,
            session_factory=session_factory,
        )
    )

    assert resultado["executor"] == "push_outbox"
    assert resultado["status_operacional"] == "healthy"
    assert resultado["limite"] == 25
    assert resultado["selecionadas"] == 0
    assert resultado["enviadas"] == 0
    assert resultado["falhas"] == 0
    assert db.close_chamado is True


def test_executor_com_falha_parcial_retorna_partial(
    monkeypatch,
):
    db = SessaoFake()

    def session_factory():
        return db

    monkeypatch.setattr(
        executar_outbox_push
        .push_outbox_service,
        "processar_lote_outbox",
        lambda db_recebido, entregador, limite: {
            "selecionadas": 2,
            "enviadas": 1,
            "falhas": 1,
            "envios": [
                {
                    "outbox_id": 1,
                }
            ],
            "erros": [
                {
                    "outbox_id": 2,
                    "erro": "temporario",
                }
            ],
        },
    )

    resultado = (
        executar_outbox_push
        .executar_outbox_push(
            session_factory=session_factory,
        )
    )

    assert (
        resultado["status_operacional"]
        == "partial"
    )

    assert resultado["falhas"] == 1
    assert db.close_chamado is True


def test_executor_erro_fatal_faz_rollback(
    monkeypatch,
):
    db = SessaoFake()

    def session_factory():
        return db

    def falhar(
        db_recebido,
        entregador,
        limite,
    ):
        raise RuntimeError(
            "falha de banco"
        )

    monkeypatch.setattr(
        executar_outbox_push
        .push_outbox_service,
        "processar_lote_outbox",
        falhar,
    )

    try:
        (
            executar_outbox_push
            .executar_outbox_push(
                session_factory=session_factory,
            )
        )

    except RuntimeError as erro:
        assert str(erro) == "falha de banco"

    else:
        raise AssertionError(
            "RuntimeError esperado."
        )

    assert db.rollback_chamado is True
    assert db.close_chamado is True


def test_criar_entregador_usa_transporte_real(
    monkeypatch,
):
    db = object()

    recebido = {}

    def fake_entregar(
        db_recebido,
        evento,
        payload,
    ):
        recebido["db"] = db_recebido
        recebido["evento"] = evento
        recebido["payload"] = payload

        return {
            "enviadas": 1,
            "falhas": 0,
            "desativadas": 0,
        }

    monkeypatch.setattr(
        executar_outbox_push
        .push_notification_service,
        "entregar_evento_outbox_push",
        fake_entregar,
    )

    entregador = (
        executar_outbox_push
        .criar_entregador(
            db
        )
    )

    evento = object()

    payload = {
        "title": "Teste",
    }

    resultado = entregador(
        evento,
        payload,
    )

    assert recebido["db"] is db
    assert recebido["evento"] is evento
    assert recebido["payload"] == payload
    assert resultado["enviadas"] == 1


def test_main_retorna_zero_em_sucesso(
    monkeypatch,
    capsys,
):
    monkeypatch.setattr(
        executar_outbox_push,
        "executar_outbox_push",
        lambda limite: {
            "executor": "push_outbox",
            "status_operacional": "healthy",
            "limite": limite,
            "selecionadas": 0,
            "enviadas": 0,
            "falhas": 0,
            "envios": [],
            "erros": [],
        },
    )

    codigo = (
        executar_outbox_push
        .main(
            [
                "--limite",
                "10",
            ]
        )
    )

    saida = capsys.readouterr()

    assert codigo == 0
    assert '"executor": "push_outbox"' in saida.out
    assert '"limite": 10' in saida.out


def test_main_retorna_dois_em_falha_fatal(
    monkeypatch,
    capsys,
):
    def falhar(
        *,
        limite,
    ):
        raise RuntimeError(
            "erro fatal"
        )

    monkeypatch.setattr(
        executar_outbox_push,
        "executar_outbox_push",
        falhar,
    )

    codigo = (
        executar_outbox_push
        .main(
            []
        )
    )

    saida = capsys.readouterr()

    assert codigo == 2
    assert '"status_operacional": "fatal"' in saida.err
    assert '"erro_tipo": "RuntimeError"' in saida.err
