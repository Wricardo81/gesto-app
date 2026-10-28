import ast
from pathlib import Path
from types import SimpleNamespace

import pytest


ROUTER = (
    Path(__file__).resolve().parent.parent
    / "routers"
    / "assinatura_stripe_router.py"
)


class CampoId:
    def __eq__(self, valor):
        return ("id", valor)


class EmpresaSimulada:
    id = CampoId()


class ConsultaSimulada:
    def __init__(self, empresa):
        self.empresa = empresa
        self.bloqueios = 0
        self.filtros = []

    def filter(self, condicao):
        self.filtros.append(condicao)
        return self

    def with_for_update(self, **kwargs):
        self.bloqueios += 1
        return self

    def one_or_none(self):
        return self.empresa

    def first(self):
        return self.empresa


class BancoSimulado:
    def __init__(self, empresa):
        self.consulta = ConsultaSimulada(empresa)
        self.commits = 0
        self.rollbacks = 0
        self.consultas = 0

    def query(self, modelo):
        assert modelo is EmpresaSimulada
        self.consultas += 1
        return self.consulta

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def carregar_bloqueio():
    codigo = ROUTER.read_text(encoding="utf-8-sig")
    arvore = ast.parse(codigo, filename=str(ROUTER))

    candidatas = [
        no for no in arvore.body
        if isinstance(no, ast.FunctionDef)
        and no.name == "bloquear_barbearia_stripe"
    ]

    assert len(candidatas) == 1, (
        "A funcao bloquear_barbearia_stripe "
        "ainda nao foi implementada."
    )

    funcao = candidatas[0]
    funcao.decorator_list = []

    ambiente = {
        "models": SimpleNamespace(
            Barbearia=EmpresaSimulada
        ),
        "ValueError": ValueError,
        "int": int,
        "str": str,
    }

    modulo = ast.fix_missing_locations(
        ast.Module(
            body=[funcao],
            type_ignores=[],
        )
    )

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return ambiente["bloquear_barbearia_stripe"]


def test_bloqueio_por_empresa_usa_for_update():
    empresa = SimpleNamespace(id=1)
    banco = BancoSimulado(empresa)

    resultado = carregar_bloqueio()(banco, 1)

    assert resultado is empresa
    assert banco.consultas == 1
    assert banco.consulta.filtros == [("id", 1)]
    assert banco.consulta.bloqueios == 1


def test_bloqueio_nao_confirma_transacao():
    banco = BancoSimulado(SimpleNamespace(id=1))

    carregar_bloqueio()(banco, 1)

    assert banco.commits == 0
    assert banco.rollbacks == 0


@pytest.mark.parametrize(
    "identificador",
    [None, "", "abc", 0, -1],
)
def test_bloqueio_rejeita_id_invalido(identificador):
    banco = BancoSimulado(SimpleNamespace(id=1))

    with pytest.raises(ValueError):
        carregar_bloqueio()(banco, identificador)

    assert banco.consultas == 0
    assert banco.commits == 0


def test_bloqueio_de_empresa_inexistente_nao_cria_registro():
    banco = BancoSimulado(None)

    resultado = carregar_bloqueio()(banco, 99)

    assert resultado is None
    assert banco.consulta.bloqueios == 1
    assert banco.commits == 0
