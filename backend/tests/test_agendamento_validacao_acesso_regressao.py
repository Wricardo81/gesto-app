from unittest.mock import patch
from datetime import datetime
import ast
from pathlib import Path

import pytest
from fastapi import HTTPException

from services.acesso_tenant_service import (
    obter_diagnostico_acesso_tenant,
)


class EmpresaSimulada:
    def __init__(
        self,
        *,
        plano_ativo,
        status_pagamento,
        vencimento_plano=None,
        dias_tolerancia=3,
    ):
        self.plano_ativo = plano_ativo
        self.status_pagamento = status_pagamento
        self.vencimento_plano = vencimento_plano
        self.dias_tolerancia = dias_tolerancia


def obter_funcao_agendamento():
    arquivo = (
        Path(__file__).resolve().parents[1]
        / "services"
        / "agendamento_service.py"
    )

    arvore = ast.parse(
        arquivo.read_text(encoding="utf-8-sig")
    )

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "criar_novo_agendamento"
    ]

    assert len(funcoes) == 1
    return funcoes[0]


def test_validacao_acesso_esta_no_fluxo_principal():
    funcao = obter_funcao_agendamento()

    chamadas = [
        no for no in funcao.body
        if isinstance(no, ast.Expr)
        and isinstance(no.value, ast.Call)
        and isinstance(no.value.func, ast.Name)
        and no.value.func.id == "validar_acesso_operacional_tenant"
    ]

    assert len(chamadas) == 1


def test_assinatura_cancelada_nao_tem_acesso():
    empresa = EmpresaSimulada(
        plano_ativo=True,
        status_pagamento="cancelado",
    )

    diagnostico = obter_diagnostico_acesso_tenant(
        empresa
    )

    assert diagnostico["acesso_ativo"] is False


def test_bloqueio_manual_impede_acesso():
    empresa = EmpresaSimulada(
        plano_ativo=False,
        status_pagamento="em_dia",
    )

    diagnostico = obter_diagnostico_acesso_tenant(
        empresa
    )

    assert diagnostico["acesso_ativo"] is False


def test_assinatura_regular_mantem_acesso():
    empresa = EmpresaSimulada(
        plano_ativo=True,
        status_pagamento="em_dia",
    )

    diagnostico = obter_diagnostico_acesso_tenant(
        empresa
    )

    assert diagnostico["acesso_ativo"] is True


def test_servico_inexistente_preserva_prioridade_404():
    funcao = obter_funcao_agendamento()

    condicionais = [
        no for no in funcao.body
        if isinstance(no, ast.If)
        and ast.unparse(no.test) == "not servico"
    ]

    assert len(condicionais) == 1

    condicional = condicionais[0]

    assert any(
        isinstance(no, ast.Raise)
        for no in condicional.body
    )

    validacoes = [
        no for no in funcao.body
        if isinstance(no, ast.Expr)
        and isinstance(no.value, ast.Call)
        and isinstance(no.value.func, ast.Name)
        and no.value.func.id == "validar_acesso_operacional_tenant"
    ]

    assert len(validacoes) == 1
    assert validacoes[0].lineno > condicional.end_lineno


# Testes comportamentais: executam a funcao real sem banco externo.

from datetime import date, timedelta
from types import SimpleNamespace

from services import agendamento_service
import models


class ProximaConsultaProfissional(Exception):
    pass


class ConsultaSimulada:
    def __init__(self, resultado):
        self.resultado = resultado

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.resultado


class BancoSimulado:
    def __init__(self, empresa, servico):
        self.empresa = empresa
        self.servico = servico
        self.consultou_profissional = False

    def query(self, modelo):
        if modelo is models.Barbearia:
            return ConsultaSimulada(self.empresa)

        if modelo is models.ServicoBarbearia:
            return ConsultaSimulada(self.servico)

        if modelo is models.Profissional:
            self.consultou_profissional = True
            raise ProximaConsultaProfissional()

        raise AssertionError(
            f"Consulta inesperada: {modelo}"
        )


def preparar_cenario_real(*, status_pagamento, servico=True):
    empresa = SimpleNamespace(
        slug="tenant-teste",
        plano_ativo=True,
        acesso_bloqueado_admin=False,
        plano_codigo="profissional",
        gateway_pagamento="stripe",
        status_assinatura="active",
        status_pagamento=status_pagamento,
        vencimento_plano=None,
        dias_tolerancia=3,
        periodo_trial_ate=datetime(2020, 1, 1),
    )

    servico_objeto = (
        SimpleNamespace(id=1, nome="Corte")
        if servico
        else None
    )

    banco = BancoSimulado(
        empresa=empresa,
        servico=servico_objeto,
    )

    dados = SimpleNamespace(
        data=(date.today() + timedelta(days=2)).isoformat(),
        horario="10:00",
        servico_id=1,
        servico="Corte",
    )

    return banco, dados


def test_fluxo_real_bloqueia_assinatura_cancelada():
    banco, dados = preparar_cenario_real(
        status_pagamento="cancelado"
    )

    with pytest.raises(HTTPException) as erro:
        with patch(
            "services.trial_service.contar_agendamentos_trial",
            return_value=0,
        ):
            agendamento_service.criar_novo_agendamento(
                banco,
                "tenant-teste",
                dados,
            )

    assert erro.value.status_code == 402
    assert erro.value.detail["codigo"] == "ASSINATURA_INATIVA"
    assert banco.consultou_profissional is False


def test_fluxo_real_permite_avancar_assinatura_regular():
    banco, dados = preparar_cenario_real(
        status_pagamento="em_dia"
    )

    with pytest.raises(ProximaConsultaProfissional):
        with patch(
            "services.trial_service.contar_agendamentos_trial",
            return_value=0,
        ):
            agendamento_service.criar_novo_agendamento(
                banco,
                "tenant-teste",
                dados,
            )

    assert banco.consultou_profissional is True


def test_fluxo_real_servico_inexistente_retorna_404():
    banco, dados = preparar_cenario_real(
        status_pagamento="cancelado",
        servico=False,
    )

    with pytest.raises(HTTPException) as erro:
        agendamento_service.criar_novo_agendamento(
            banco,
            "tenant-teste",
            dados,
        )

    assert erro.value.status_code == 404
    assert banco.consultou_profissional is False
