"""Rollback real da conversao da fila no PostgreSQL de homologacao."""

import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

import models
from main import app
from routers import fila_espera_router
from services import agendamento_service

from test_concorrencia_fila_espera_postgres import engine_pg
from test_http_fila_espera import cabecalho


HORARIO = "10:30"


def test_rollback_desfaz_agendamento_outbox_e_preserva_fila(
    engine_pg,
    monkeypatch,
):
    tenant = "pg-fila-rollback-" + uuid.uuid4().hex[:16]
    Sessao = sessionmaker(bind=engine_pg)
    data_alvo = (date.today() + timedelta(days=10)).isoformat()

    ids = {}
    commit_interceptado = []
    overrides_anteriores = dict(app.dependency_overrides)

    def override_get_db():
        with Sessao() as db:
            commit_original = db.commit

            def falhar_no_commit_final():
                agendamentos = (
                    db.query(models.Agendamento)
                    .filter(
                        models.Agendamento.barbearia_slug == tenant
                    )
                    .all()
                )

                eventos = (
                    db.query(models.OutboxPush)
                    .filter(
                        models.OutboxPush.barbearia_slug == tenant
                    )
                    .all()
                )

                item = db.get(models.FilaEspera, ids["item_id"])

                assert len(agendamentos) == 1, (
                    "Agendamento nao foi criado antes do commit."
                )
                assert len(eventos) == 1, (
                    "Outbox nao foi criada antes do commit."
                )
                assert item is not None
                assert item.status == "agendado"
                assert eventos[0].agendamento_id == agendamentos[0].id

                commit_interceptado.append(True)

                raise RuntimeError(
                    "falha_controlada_commit_final_fila"
                )

            db.commit = falhar_no_commit_final

            try:
                yield db
            finally:
                db.commit = commit_original
                db.rollback()

    try:
        with Sessao() as db:
            empresa = models.Barbearia(
                slug=tenant,
                nome="Homologacao Rollback Fila",
                plano_ativo=True,
            )

            servico = models.ServicoBarbearia(
                barbearia_slug=tenant,
                nome="Corte Rollback Fila",
                preco=50,
                duracao=30,
            )

            profissional = models.Profissional(
                barbearia_slug=tenant,
                nome="Profissional Rollback Fila",
                comissao_tipo="nenhuma",
                comissao_valor=0,
            )

            db.add_all([empresa, servico, profissional])
            db.flush()

            ids["servico_id"] = servico.id
            ids["profissional_id"] = profissional.id

            db.add(
                models.ServicoProfissional(
                    barbearia_slug=tenant,
                    servico_id=servico.id,
                    profissional_id=profissional.id,
                )
            )

            item = models.FilaEspera(
                barbearia_slug=tenant,
                cliente_nome="Cliente Rollback",
                telefone_cliente="81999999999",
                servico=servico.nome,
                profissional_preferido=profissional.nome,
                data_desejada=date.fromisoformat(data_alvo),
                periodo_preferido="qualquer",
                prioridade="normal",
                status="aguardando",
                origem="teste_rollback",
            )

            db.add(item)
            db.commit()
            db.refresh(item)

            ids["item_id"] = item.id

        app.dependency_overrides[
            fila_espera_router.get_db
        ] = override_get_db

        # Somente a disponibilidade e controlada.
        # A criacao do agendamento e da outbox permanece real.
        monkeypatch.setattr(
            agendamento_service,
            "obter_horarios_disponiveis",
            lambda **kwargs: {
                "horarios_disponiveis": [HORARIO],
            },
        )

        with TestClient(app) as client:
            with pytest.raises(
                RuntimeError,
                match="falha_controlada_commit_final_fila",
            ):
                client.post(
                    f"/api/{tenant}/admin/fila-espera/"
                    f"{ids['item_id']}/agendar",
                    headers=cabecalho(
                        tenant_slug=tenant,
                        permissoes=["gerenciar_fila_espera"],
                    ),
                    json={
                        "data": data_alvo,
                        "horario": HORARIO,
                        "servico_id": ids["servico_id"],
                        "profissional_id": ids["profissional_id"],
                    },
                )

        assert commit_interceptado == [True]

        with Sessao() as verificacao:
            agendamentos = (
                verificacao.query(models.Agendamento)
                .filter(
                    models.Agendamento.barbearia_slug == tenant
                )
                .count()
            )

            eventos = (
                verificacao.query(models.OutboxPush)
                .filter(
                    models.OutboxPush.barbearia_slug == tenant
                )
                .count()
            )

            item = verificacao.get(
                models.FilaEspera,
                ids["item_id"],
            )

            assert agendamentos == 0, (
                "Agendamento persistiu apos rollback."
            )
            assert eventos == 0, (
                "Outbox persistiu apos rollback."
            )
            assert item is not None
            assert item.status == "aguardando"
            assert item.agendado_em is None

        # Nova tentativa apos o rollback: uma sessao limpa,
        # sem a falha artificial no commit.
        def override_get_db_recuperacao():
            with Sessao() as db:
                yield db

        app.dependency_overrides[
            fila_espera_router.get_db
        ] = override_get_db_recuperacao

        with TestClient(app) as client:
            resposta = client.post(
                f"/api/{tenant}/admin/fila-espera/"
                f"{ids['item_id']}/agendar",
                headers=cabecalho(
                    tenant_slug=tenant,
                    permissoes=["gerenciar_fila_espera"],
                ),
                json={
                    "data": data_alvo,
                    "horario": HORARIO,
                    "servico_id": ids["servico_id"],
                    "profissional_id": ids["profissional_id"],
                },
            )

        assert resposta.status_code == 201, resposta.text

        with Sessao() as verificacao:
            agendamentos = (
                verificacao.query(models.Agendamento)
                .filter(
                    models.Agendamento.barbearia_slug == tenant
                )
                .all()
            )

            eventos = (
                verificacao.query(models.OutboxPush)
                .filter(
                    models.OutboxPush.barbearia_slug == tenant
                )
                .all()
            )

            item = verificacao.get(
                models.FilaEspera,
                ids["item_id"],
            )

            assert len(agendamentos) == 1
            assert len(eventos) == 1
            assert eventos[0].agendamento_id == agendamentos[0].id
            assert item is not None
            assert item.status == "agendado"
            assert item.agendado_em is not None

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides_anteriores)

        # Limpeza restrita ao tenant unico do teste.
        with engine_pg.begin() as conn:
            conn.execute(text(
                "SET LOCAL statement_timeout = '15000ms'"
            ))
            conn.execute(text(
                "SET LOCAL lock_timeout = '5000ms'"
            ))

            for tabela in (
                "outbox_push",
                "agendamentos",
                "fila_espera",
                "servico_profissionais",
                "profissionais",
                "servicos",
            ):
                conn.execute(
                    text(
                        f"DELETE FROM public.{tabela} "
                        "WHERE barbearia_slug = :tenant"
                    ),
                    {"tenant": tenant},
                )

            conn.execute(
                text(
                    "DELETE FROM public.barbearias "
                    "WHERE slug = :tenant"
                ),
                {"tenant": tenant},
            )


def test_sucesso_persiste_agendamento_outbox_e_fila(
    engine_pg,
    monkeypatch,
):
    tenant = "pg-fila-sucesso-" + uuid.uuid4().hex[:16]
    Sessao = sessionmaker(bind=engine_pg)
    data_alvo = (date.today() + timedelta(days=11)).isoformat()
    ids = {}
    overrides_anteriores = dict(app.dependency_overrides)

    def override_get_db():
        with Sessao() as db:
            yield db

    try:
        with Sessao() as db:
            empresa = models.Barbearia(
                slug=tenant,
                nome="Homologacao Sucesso Fila",
                plano_ativo=True,
            )
            servico = models.ServicoBarbearia(
                barbearia_slug=tenant,
                nome="Corte Sucesso Fila",
                preco=50,
                duracao=30,
            )
            profissional = models.Profissional(
                barbearia_slug=tenant,
                nome="Profissional Sucesso Fila",
                comissao_tipo="nenhuma",
                comissao_valor=0,
            )

            db.add_all([empresa, servico, profissional])
            db.flush()

            ids["servico_id"] = servico.id
            ids["profissional_id"] = profissional.id

            db.add(
                models.ServicoProfissional(
                    barbearia_slug=tenant,
                    servico_id=servico.id,
                    profissional_id=profissional.id,
                )
            )

            item = models.FilaEspera(
                barbearia_slug=tenant,
                cliente_nome="Cliente Sucesso",
                telefone_cliente="81999999999",
                servico=servico.nome,
                profissional_preferido=profissional.nome,
                data_desejada=date.fromisoformat(data_alvo),
                periodo_preferido="qualquer",
                prioridade="normal",
                status="aguardando",
                origem="teste_sucesso",
            )

            db.add(item)
            db.commit()
            db.refresh(item)
            ids["item_id"] = item.id

        app.dependency_overrides[
            fila_espera_router.get_db
        ] = override_get_db

        monkeypatch.setattr(
            agendamento_service,
            "obter_horarios_disponiveis",
            lambda **kwargs: {
                "horarios_disponiveis": [HORARIO],
            },
        )

        rota = (
            f"/api/{tenant}/admin/fila-espera/"
            f"{ids['item_id']}/agendar"
        )

        cabecalhos = cabecalho(
            tenant_slug=tenant,
            permissoes=["gerenciar_fila_espera"],
        )

        dados = {
            "data": data_alvo,
            "horario": HORARIO,
            "servico_id": ids["servico_id"],
            "profissional_id": ids["profissional_id"],
        }

        with TestClient(app) as client:
            primeira = client.post(
                rota,
                headers=cabecalhos,
                json=dados,
            )

            assert primeira.status_code == 201, primeira.text

            segunda = client.post(
                rota,
                headers=cabecalhos,
                json=dados,
            )

            assert segunda.status_code == 409, segunda.text

        with Sessao() as verificacao:
            agendamentos = (
                verificacao.query(models.Agendamento)
                .filter(
                    models.Agendamento.barbearia_slug == tenant
                )
                .all()
            )

            eventos = (
                verificacao.query(models.OutboxPush)
                .filter(
                    models.OutboxPush.barbearia_slug == tenant
                )
                .all()
            )

            item = verificacao.get(
                models.FilaEspera,
                ids["item_id"],
            )

            assert len(agendamentos) == 1
            assert len(eventos) == 1

            agendamento = agendamentos[0]
            evento = eventos[0]

            assert agendamento.servico_id == ids["servico_id"]
            assert agendamento.profissional_id == ids["profissional_id"]
            assert agendamento.status == "confirmado"

            assert evento.agendamento_id == agendamento.id
            assert evento.evento == "novo_agendamento"
            assert evento.chave_idempotencia == (
                f"novo-agendamento:{agendamento.id}"
            )

            assert item is not None
            assert item.status == "agendado"
            assert item.agendado_em is not None

            assert primeira.json()["agendamento"]["id"] == (
                agendamento.id
            )

    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(overrides_anteriores)

        with engine_pg.begin() as conn:
            conn.execute(text(
                "SET LOCAL statement_timeout = '15000ms'"
            ))
            conn.execute(text(
                "SET LOCAL lock_timeout = '5000ms'"
            ))

            for tabela in (
                "outbox_push",
                "agendamentos",
                "fila_espera",
                "servico_profissionais",
                "profissionais",
                "servicos",
            ):
                conn.execute(
                    text(
                        f"DELETE FROM public.{tabela} "
                        "WHERE barbearia_slug = :tenant"
                    ),
                    {"tenant": tenant},
                )

            conn.execute(
                text(
                    "DELETE FROM public.barbearias "
                    "WHERE slug = :tenant"
                ),
                {"tenant": tenant},
            )
