from types import SimpleNamespace

import pytest

from services import politica_acesso_assinatura as politica


@pytest.mark.parametrize(
    "admin,ativo,bloqueado,ambiguo",
    [
        (True, True, True, False),
        (True, False, True, False),
        (False, False, False, False),
        (False, True, False, False),
        (None, False, False, True),
        (None, True, False, False),
        (None, None, False, True),
    ],
)
def test_classificacao_administrativa(
    admin,
    ativo,
    bloqueado,
    ambiguo,
):
    empresa = SimpleNamespace(
        acesso_bloqueado_admin=admin,
        plano_ativo=ativo,
    )

    resultado = politica.classificar_estado_administrativo(
        empresa
    )

    assert resultado.bloqueio_admin is bloqueado
    assert resultado.legado_ambiguo is ambiguo


def test_modelo_legado_sem_coluna_nova():
    empresa = SimpleNamespace(
        plano_ativo=False,
    )

    resultado = politica.classificar_estado_administrativo(
        empresa
    )

    assert resultado.bloqueio_admin is False
    assert resultado.legado_ambiguo is True


def test_checkout_novo_pendente_nao_equivale_a_bloqueio():
    empresa = SimpleNamespace(
        acesso_bloqueado_admin=False,
        plano_ativo=False,
        status_assinatura="checkout_criado",
        status_pagamento="pendente",
    )

    classificacao = (
        politica.classificar_estado_administrativo(empresa)
    )

    decisao = politica.decidir_acesso_assinatura(
        status_assinatura=empresa.status_assinatura,
        status_pagamento=empresa.status_pagamento,
        trial_valido=True,
        bloqueio_admin=classificacao.bloqueio_admin,
        legado_ambiguo=classificacao.legado_ambiguo,
    )

    assert decisao.acesso_liberado is True
    assert decisao.motivo == "TRIAL_VALIDO"


def test_checkout_legado_ambiguo_continua_bloqueado():
    empresa = SimpleNamespace(
        plano_ativo=False,
        status_assinatura="checkout_criado",
        status_pagamento="pendente",
    )

    classificacao = (
        politica.classificar_estado_administrativo(empresa)
    )

    decisao = politica.decidir_acesso_assinatura(
        status_assinatura=empresa.status_assinatura,
        status_pagamento=empresa.status_pagamento,
        trial_valido=True,
        bloqueio_admin=classificacao.bloqueio_admin,
        legado_ambiguo=classificacao.legado_ambiguo,
    )

    assert decisao.acesso_liberado is False
    assert decisao.motivo == "LEGADO_AMBIGUO"
