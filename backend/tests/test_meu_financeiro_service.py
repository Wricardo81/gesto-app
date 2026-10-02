from datetime import datetime

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import models
from services import comissao_service


def criar_sessao():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    models.ComissaoAtendimento.__table__.create(
        bind=engine
    )

    models.RepasseProfissional.__table__.create(
        bind=engine
    )

    Session = sessionmaker(bind=engine)

    return Session()


def test_meu_financeiro_separa_pendente_e_recebido():
    db = criar_sessao()

    try:
        repasse = models.RepasseProfissional(
            barbearia_slug="tenant-teste",
            profissional_nome="Ricardo",
            valor=200.0,
            pago_em=datetime(2026, 10, 1, 12, 0, 0),
        )

        db.add(repasse)
        db.flush()

        paga = models.ComissaoAtendimento(
            barbearia_slug="tenant-teste",
            agendamento_id=1,
            profissional_nome="Ricardo",
            servico="Corte",
            valor_atendimento=1000.0,
            comissao_tipo="percentual",
            comissao_regra_valor=20.0,
            valor_comissao=200.0,
            status="pago",
            repasse_id=repasse.id,
            pago_em=datetime(2026, 10, 1, 12, 0, 0),
        )

        pendente = models.ComissaoAtendimento(
            barbearia_slug="tenant-teste",
            agendamento_id=2,
            profissional_nome="Ricardo",
            servico="Barba",
            valor_atendimento=500.0,
            comissao_tipo="percentual",
            comissao_regra_valor=20.0,
            valor_comissao=100.0,
            status="pendente",
        )

        outro_profissional = models.ComissaoAtendimento(
            barbearia_slug="tenant-teste",
            agendamento_id=3,
            profissional_nome="Outro",
            servico="Corte",
            valor_atendimento=9999.0,
            comissao_tipo="percentual",
            comissao_regra_valor=50.0,
            valor_comissao=4999.5,
            status="pendente",
        )

        db.add_all([
            paga,
            pendente,
            outro_profissional,
        ])

        db.commit()

        resultado = (
            comissao_service
            .obter_meu_financeiro_profissional(
                db=db,
                tenant_slug="tenant-teste",
                profissional_nome="Ricardo",
            )
        )

        assert resultado["profissional"] == "Ricardo"
        assert resultado["quantidade_atendimentos"] == 2

        assert resultado["producao_total"] == 1500.0
        assert resultado["comissao_total"] == 300.0

        assert resultado["comissao_pendente"] == 100.0
        assert resultado["total_recebido"] == 200.0

        assert len(
            resultado["comissoes_pendentes"]
        ) == 1

        assert resultado[
            "comissoes_pendentes"
        ][0]["agendamento_id"] == 2

        assert resultado["ultimo_repasse"] is not None
        assert resultado["ultimo_repasse"]["valor"] == 200.0

    finally:
        db.close()


def test_meu_financeiro_isola_tenant():
    db = criar_sessao()

    try:
        db.add(
            models.ComissaoAtendimento(
                barbearia_slug="outro-tenant",
                agendamento_id=10,
                profissional_nome="Ricardo",
                servico="Corte",
                valor_atendimento=5000.0,
                comissao_tipo="percentual",
                comissao_regra_valor=50.0,
                valor_comissao=2500.0,
                status="pendente",
            )
        )

        db.commit()

        resultado = (
            comissao_service
            .obter_meu_financeiro_profissional(
                db=db,
                tenant_slug="tenant-teste",
                profissional_nome="Ricardo",
            )
        )

        assert resultado["quantidade_atendimentos"] == 0
        assert resultado["producao_total"] == 0
        assert resultado["comissao_total"] == 0
        assert resultado["comissao_pendente"] == 0
        assert resultado["total_recebido"] == 0

    finally:
        db.close()