from datetime import date, datetime
from types import SimpleNamespace

import models

from routers.aviso_router import (
    marcar_aviso_lido_admin,
    router,
    serializar_aviso_admin,
)


def criar_aviso():
    return SimpleNamespace(
        id=91,
        titulo="Comunicado de teste",
        mensagem="Mensagem",
        tipo="info",
        prioridade="alta",
        segmentacao_audiencia="sem_segmentacao",
        tenant_slug="tenant-teste",
        global_para_todos=False,
        ativo=True,
        fixado=False,
        dispensavel=True,
        data_inicio=None,
        data_fim=None,
        criado_em=datetime(
            2026,
            10,
            8,
            12,
            0,
            0,
        ),
    )


class FakeQuery:
    def __init__(
        self,
        first_result=None,
    ):
        self.first_result = first_result

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.first_result


class FakeDB:
    def __init__(
        self,
        aviso,
        leitura=None,
    ):
        self.aviso = aviso
        self.leitura = leitura
        self.adicionados = []
        self.commits = 0
        self.rollbacks = 0

    def query(self, entidade):
        if entidade is models.AvisoPlataforma:
            return FakeQuery(
                self.aviso
            )

        if entidade is models.AvisoLidoTenant:
            return FakeQuery(
                self.leitura
            )

        raise AssertionError(
            f"Query inesperada: {entidade}"
        )

    def add(self, objeto):
        self.adicionados.append(
            objeto
        )

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def test_serializador_admin_retorna_nao_lido():
    aviso = criar_aviso()

    dados = serializar_aviso_admin(
        aviso,
        None,
    )

    assert dados["lido"] is False
    assert dados["lido_em"] is None


def test_serializador_admin_retorna_leitura():
    aviso = criar_aviso()

    leitura = SimpleNamespace(
        aviso_id=aviso.id,
        tenant_slug="tenant-teste",
        lido_em=datetime(
            2026,
            10,
            8,
            12,
            30,
            0,
        ),
    )

    dados = serializar_aviso_admin(
        aviso,
        leitura,
    )

    assert dados["lido"] is True

    assert (
        dados["lido_em"]
        == "2026-10-08T12:30:00"
    )


def test_router_expoe_endpoint_marcar_como_lido():
    rotas = {
        (
            rota.path,
            tuple(
                sorted(
                    rota.methods or []
                )
            ),
        )
        for rota in router.routes
    }

    assert (
        (
            "/api/{tenant_slug}/admin/avisos/"
            "{aviso_id}/ler",
            ("POST",),
        )
        in rotas
    )


def test_marcar_leitura_cria_registro():
    aviso = criar_aviso()

    db = FakeDB(
        aviso=aviso,
        leitura=None,
    )

    resposta = marcar_aviso_lido_admin(
        tenant_slug="tenant-teste",
        aviso_id=aviso.id,
        db=db,
        _usuario_admin="tenant-teste",
    )

    assert resposta["lido"] is True
    assert resposta["aviso_id"] == aviso.id

    assert len(db.adicionados) == 1
    assert db.commits == 1

    leitura = db.adicionados[0]

    assert isinstance(
        leitura,
        models.AvisoLidoTenant,
    )

    assert leitura.aviso_id == aviso.id

    assert (
        leitura.tenant_slug
        == "tenant-teste"
    )

    assert leitura.lido_em is not None


def test_marcar_leitura_e_idempotente():
    aviso = criar_aviso()

    leitura = SimpleNamespace(
        aviso_id=aviso.id,
        tenant_slug="tenant-teste",
        lido_em=datetime(
            2026,
            10,
            8,
            13,
            0,
            0,
        ),
    )

    db = FakeDB(
        aviso=aviso,
        leitura=leitura,
    )

    resposta = marcar_aviso_lido_admin(
        tenant_slug="tenant-teste",
        aviso_id=aviso.id,
        db=db,
        _usuario_admin="tenant-teste",
    )

    assert resposta["lido"] is True

    assert (
        resposta["lido_em"]
        == "2026-10-08T13:00:00"
    )

    assert db.adicionados == []
    assert db.commits == 0


def test_marcar_leitura_nao_depende_de_ser_dispensavel():
    aviso = criar_aviso()
    aviso.dispensavel = False

    db = FakeDB(
        aviso=aviso,
        leitura=None,
    )

    resposta = marcar_aviso_lido_admin(
        tenant_slug="tenant-teste",
        aviso_id=aviso.id,
        db=db,
        _usuario_admin="tenant-teste",
    )

    assert resposta["lido"] is True
    assert len(db.adicionados) == 1
