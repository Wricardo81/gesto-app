import ast
from datetime import datetime, UTC
from pathlib import Path
from types import SimpleNamespace


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)


class EmpresaSimulada:
    def __init__(self):
        self.id = 1
        self.status_assinatura = "trial"
        self.status_pagamento = "trial"
        self.plano_ativo = True
        self.plano_codigo = "essencial"
        self.plano_periodicidade = "mensal"
        self.valor_mensal = 59.0
        self.gateway_pagamento = None
        self.stripe_subscription_id = "sub_teste"
        self.ultimo_pagamento_em = None
        self.ultima_cobranca_status = None
        self.assinatura_iniciada_em = None
        self.assinatura_renova_em = None
        self.periodo_trial_ate = None
        self.vencimento_plano = None


class ConsultaSimulada:
    def __init__(self, empresa):
        self.empresa = empresa

    def filter(self, *args, **kwargs):
        return self

    def first(self):
        return self.empresa


class BancoSimulado:
    def __init__(self, empresa):
        self.empresa = empresa
        self.commits = 0

    def query(self, *args):
        return ConsultaSimulada(self.empresa)

    def commit(self):
        self.commits += 1


def preparar_funcoes_reais():
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    nomes = {
        "atualizar_barbearia_por_assinatura",
        "atualizar_barbearia_por_invoice",
    }

    funcoes = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name in nomes
    ]

    assert {no.name for no in funcoes} == nomes

    modelo_simulado = type(
        "BarbeariaSimulada",
        (),
        {
            "id": 1,
            "stripe_subscription_id": "sub_teste",
        },
    )

    ambiente = {
        "Session": object,
        "datetime": datetime,
        "UTC": UTC,
        # Este adaptador preserva a consulta do banco
        # ficticio. O FOR UPDATE real e validado em
        # testes proprios de bloqueio transacional.
        "bloquear_barbearia_stripe": (
            lambda db, barbearia_id: (
                db.query(modelo_simulado)
                .filter(modelo_simulado.id == int(barbearia_id))
                .first()
            )
        ),
        "models": SimpleNamespace(
            Barbearia=modelo_simulado
        ),
        "timestamp_para_datetime": lambda valor: None,
        "capturar_estado_assinatura": lambda empresa: {},
        "registrar_evento_ciclo_vida_assinatura":
            lambda *args, **kwargs: None,
        "obter_plano_assinatura": lambda codigo: None,
    }

    modulo = ast.fix_missing_locations(
        ast.Module(body=funcoes, type_ignores=[])
    )

    # Executa apenas as duas funcoes extraidas do codigo real.
    # Nenhum router, banco ou cliente Stripe e importado.
    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return (
        ambiente["atualizar_barbearia_por_assinatura"],
        ambiente["atualizar_barbearia_por_invoice"],
    )


def criar_cenario():
    empresa = EmpresaSimulada()
    banco = BancoSimulado(empresa)
    assinatura, fatura = preparar_funcoes_reais()

    evento_trial = {
        "id": "sub_teste",
        "metadata": {
            "barbearia_id": "1",
        },
        "status": "trialing",
    }

    evento_fatura_paga = {
        "id": "in_teste",
        "subscription": "sub_teste",
        "status": "paid",
    }

    return (
        empresa,
        banco,
        assinatura,
        fatura,
        evento_trial,
        evento_fatura_paga,
    )


def test_trialing_nao_registra_pagamento():
    empresa, banco, assinatura, _, trial, _ = criar_cenario()

    assinatura(banco, trial)

    assert empresa.status_assinatura == "trialing"
    assert empresa.status_pagamento == "trial"
    assert empresa.plano_ativo is True
    assert empresa.ultimo_pagamento_em is None
    assert banco.commits == 1


def test_invoice_paid_confirma_pagamento_apos_trial():
    empresa, banco, assinatura, fatura, trial, paga = criar_cenario()

    assinatura(banco, trial)
    fatura(banco, paga)

    assert empresa.status_pagamento == "em_dia"
    assert empresa.ultima_cobranca_status == "paid"
    assert empresa.ultimo_pagamento_em is not None
    assert banco.commits == 2


def test_trialing_atrasado_nao_apaga_pagamento_confirmado():
    empresa, banco, assinatura, fatura, trial, paga = criar_cenario()

    assinatura(banco, trial)
    fatura(banco, paga)

    data_pagamento_confirmado = empresa.ultimo_pagamento_em

    # Simula entrega posterior de uma atualizacao antiga.
    assinatura(banco, trial)

    assert empresa.ultima_cobranca_status == "paid"
    assert empresa.status_pagamento == "em_dia", (
        "Evento trialing atrasado apagou a confirmacao "
        "financeira de invoice.paid."
    )
    assert empresa.ultimo_pagamento_em == data_pagamento_confirmado
    assert banco.commits == 3
