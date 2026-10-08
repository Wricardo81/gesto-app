from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.routing import APIRoute

import models
from database import SessaoLocal
from routers.saas_router import (
    AtualizarAcaoRecuperacaoSaas,
    CriarAcaoRecuperacaoSaas,
    atualizar_acao_recuperacao_saas,
    criar_acao_recuperacao_saas,
    listar_acoes_recuperacao_saas,
    router,
)


ROOT = Path(__file__).resolve().parents[2]

ROUTER_TEXT = (
    ROOT
    / "backend"
    / "routers"
    / "saas_router.py"
).read_text(
    encoding="utf-8"
)


def test_rotas_recuperacao_existem():
    metodos_por_rota = {}

    for rota in router.routes:
        if not isinstance(
            rota,
            APIRoute,
        ):
            continue

        metodos_por_rota[
            rota.path
        ] = rota.methods

    assert (
        "/api/saas/retencao/recuperacao"
        in metodos_por_rota
    )

    assert (
        "GET"
        in metodos_por_rota[
            "/api/saas/retencao/recuperacao"
        ]
    )

    caminho = (
        "/api/saas/retencao/recuperacao/"
        "{barbearia_id}"
    )

    assert caminho in metodos_por_rota

    assert (
        "POST"
        in metodos_por_rota[
            caminho
        ]
    )

    caminho_acao = (
        "/api/saas/retencao/recuperacao/"
        "{acao_id}"
    )

    assert caminho_acao in metodos_por_rota

    assert (
        "PATCH"
        in metodos_por_rota[
            caminho_acao
        ]
    )


def test_api_exige_admin_saas():
    inicio = ROUTER_TEXT.find(
        '@router.get("/retencao/recuperacao")'
    )

    assert inicio >= 0

    bloco = ROUTER_TEXT[
        inicio:
    ]

    assert (
        "obter_saas_admin_logado"
        in bloco
    )


def test_status_e_canais_sao_controlados():
    for valor in [
        '"pendente"',
        '"em_andamento"',
        '"concluida"',
        '"sem_sucesso"',
        '"interno"',
        '"email"',
        '"whatsapp"',
        '"telefone"',
    ]:
        assert valor in ROUTER_TEXT


def test_fluxo_real_criar_listar_atualizar_e_limpar():
    db = SessaoLocal()

    acao_id = None

    try:
        barbearia = (
            db.query(
                models.Barbearia
            )
            .order_by(
                models.Barbearia.id.asc()
            )
            .first()
        )

        assert barbearia is not None

        criada = (
            criar_acao_recuperacao_saas(
                barbearia_id=barbearia.id,
                dados=CriarAcaoRecuperacaoSaas(
                    canal="interno",
                    motivo="Validacao automatizada 19D.2",
                    observacao=(
                        "Registro temporario de teste."
                    ),
                ),
                db=db,
                _usuario_admin=(
                    "teste-automatizado-19d2"
                ),
            )
        )

        acao = criada["acao"]

        acao_id = acao["id"]

        assert (
            acao["barbearia_id"]
            == barbearia.id
        )

        assert (
            acao["tenant_slug"]
            == barbearia.slug
        )

        assert (
            acao["status"]
            == "pendente"
        )

        listagem = (
            listar_acoes_recuperacao_saas(
                barbearia_id=barbearia.id,
                status=None,
                db=db,
                _usuario_admin=(
                    "teste-automatizado-19d2"
                ),
            )
        )

        assert any(
            item["id"] == acao_id
            for item in listagem["acoes"]
        )

        atualizada = (
            atualizar_acao_recuperacao_saas(
                acao_id=acao_id,
                dados=AtualizarAcaoRecuperacaoSaas(
                    status="concluida",
                    observacao=(
                        "Acao concluida no teste."
                    ),
                ),
                db=db,
                _usuario_admin=(
                    "teste-automatizado-19d2"
                ),
            )
        )

        acao_atualizada = (
            atualizada["acao"]
        )

        assert (
            acao_atualizada["status"]
            == "concluida"
        )

        assert (
            acao_atualizada["concluido_em"]
            is not None
        )

    finally:
        if acao_id is not None:
            (
                db.query(
                    models.AcaoRecuperacaoSaas
                )
                .filter(
                    models.AcaoRecuperacaoSaas.id
                    == acao_id
                )
                .delete(
                    synchronize_session=False
                )
            )

            db.commit()

        db.close()


def test_criacao_rejeita_canal_invalido():
    db = SessaoLocal()

    try:
        barbearia = (
            db.query(
                models.Barbearia
            )
            .order_by(
                models.Barbearia.id.asc()
            )
            .first()
        )

        assert barbearia is not None

        with pytest.raises(
            HTTPException
        ) as erro:
            criar_acao_recuperacao_saas(
                barbearia_id=barbearia.id,
                dados=CriarAcaoRecuperacaoSaas(
                    canal="telegram",
                    motivo="Teste de canal invalido",
                ),
                db=db,
                _usuario_admin="teste",
            )

        assert (
            erro.value.status_code
            == 422
        )

    finally:
        db.close()


def test_atualizacao_rejeita_status_invalido():
    db = SessaoLocal()

    try:
        with pytest.raises(
            HTTPException
        ) as erro:
            listar_acoes_recuperacao_saas(
                barbearia_id=None,
                status="status-inexistente",
                db=db,
                _usuario_admin="teste",
            )

        assert (
            erro.value.status_code
            == 422
        )

    finally:
        db.close()
