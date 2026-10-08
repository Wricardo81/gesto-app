from datetime import datetime

import services.retencao_historico_service as service


class FakeEvento:
    def __init__(
        self,
        *,
        ocorrido_em=None,
    ):
        self.ocorrido_em = ocorrido_em


class FakeQuery:
    def __init__(
        self,
        *,
        primeiro=None,
        total=0,
    ):
        self.primeiro = primeiro
        self.total = total

    def filter(self, *args):
        return self

    def order_by(self, *args):
        return self

    def first(self):
        return self.primeiro

    def count(self):
        return self.total


class FakeSession:
    def __init__(
        self,
        queries,
    ):
        self.queries = list(
            queries
        )

    def query(self, *args):
        if not self.queries:
            raise AssertionError(
                "Consulta inesperada."
            )

        return self.queries.pop(0)


class FakeBarbearia:
    id = 7
    slug = "tenant-teste"


def test_estado_sem_baseline_nao_inventa_historico():
    db = FakeSession(
        [
            FakeQuery(
                primeiro=None,
            ),
            FakeQuery(
                total=0,
            ),
        ]
    )

    resultado = (
        service.obter_estado_historico_retencao(
            db,
            7,
        )
    )

    assert resultado.possui_baseline is False
    assert resultado.baseline_em is None
    assert resultado.total_eventos_observados == 0
    assert resultado.historico_pronto is False


def test_estado_com_baseline_fica_observavel():
    instante = datetime(
        2026,
        10,
        8,
        17,
        30,
    )

    db = FakeSession(
        [
            FakeQuery(
                primeiro=FakeEvento(
                    ocorrido_em=instante,
                )
            ),
            FakeQuery(
                total=1,
            ),
        ]
    )

    resultado = (
        service.obter_estado_historico_retencao(
            db,
            7,
        )
    )

    assert resultado.possui_baseline is True
    assert resultado.baseline_em == instante
    assert resultado.total_eventos_observados == 1
    assert resultado.historico_pronto is True


def test_criar_baseline_e_idempotente_se_ja_existe():
    existente = FakeEvento(
        ocorrido_em=datetime(
            2026,
            10,
            8,
            17,
            30,
        )
    )

    db = FakeSession(
        [
            FakeQuery(
                primeiro=existente,
            ),
        ]
    )

    resultado = (
        service.criar_baseline_observacao_retencao(
            db,
            FakeBarbearia(),
        )
    )

    assert resultado is existente


def test_criar_baseline_registra_estado_atual_sem_backdate(
    monkeypatch,
):
    db = FakeSession(
        [
            FakeQuery(
                primeiro=None,
            ),
        ]
    )

    estado_atual = object()
    chamadas = {}

    monkeypatch.setattr(
        service,
        "capturar_estado_assinatura",
        lambda barbearia: estado_atual,
    )

    def registrar(
        db_recebido,
        **kwargs,
    ):
        chamadas.update(
            kwargs
        )

        return "evento-baseline"

    monkeypatch.setattr(
        service,
        "registrar_evento_ciclo_vida_assinatura",
        registrar,
    )

    resultado = (
        service.criar_baseline_observacao_retencao(
            db,
            FakeBarbearia(),
        )
    )

    assert resultado == "evento-baseline"

    assert (
        chamadas["tipo_evento"]
        == "baseline_observacao_retencao"
    )

    assert (
        chamadas["origem"]
        == "retencao_baseline"
    )

    assert (
        chamadas["estado_anterior"]
        is estado_atual
    )

    assert (
        chamadas["estado_novo"]
        is estado_atual
    )

    assert (
        chamadas["registrar_sem_alteracao"]
        is True
    )

    assert (
        chamadas["detalhes"][
            "historico_anterior_inferido"
        ]
        is False
    )
