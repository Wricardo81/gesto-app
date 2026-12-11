
import re

from cliente_final_protecao_evidencias_rascunho_630f import (
    obter_ddl_protecao_630f,
)


def comandos():
    return obter_ddl_protecao_630f()


def test_630f_quatro_comandos_separados():
    ddl = comandos()

    assert len(ddl) == 4
    assert all(isinstance(item, str) for item in ddl)
    assert all(item.endswith(";") for item in ddl)

    assert sum(
        "CREATE OR REPLACE FUNCTION" in item.upper()
        for item in ddl
    ) == 2

    assert sum(
        "CREATE TRIGGER" in item.upper()
        for item in ddl
    ) == 2


def test_630f_consentimentos_imutaveis():
    funcao, trigger, _, _ = comandos()

    assert "RETURNS trigger" in funcao
    assert "RAISE EXCEPTION" in funcao

    assert "BEFORE UPDATE OR DELETE" in trigger
    assert "ON cliente_final_consentimentos" in trigger
    assert "FOR EACH ROW" in trigger

    assert (
        "EXECUTE FUNCTION "
        "cf_bloquear_mutacao_consentimentos_630f()"
    ) in trigger


def test_630f_comprovantes_imutaveis():
    _, _, funcao, trigger = comandos()

    assert "RETURNS trigger" in funcao
    assert "RAISE EXCEPTION" in funcao

    assert "BEFORE UPDATE OR DELETE" in trigger
    assert "ON cliente_final_comprovantes_usados" in trigger
    assert "FOR EACH ROW" in trigger

    assert (
        "EXECUTE FUNCTION "
        "cf_bloquear_mutacao_comprovantes_630f()"
    ) in trigger


def test_630f_escopo_restrito_e_sem_limpeza():
    ddl = comandos()

    triggers = (ddl[1], ddl[3])

    tabelas = re.findall(
        r"(?im)^\s*ON\s+([a-z0-9_]+)\s*$",
        "\n".join(triggers),
    )

    assert tabelas == [
        "cliente_final_consentimentos",
        "cliente_final_comprovantes_usados",
    ]

    for comando in ddl:
        assert "TRUNCATE" not in comando.upper()
        assert "DROP TABLE" not in comando.upper()
        assert "ALTER TABLE" not in comando.upper()

    assert (
        "cliente_final_documentos_versoes"
        not in "\n".join(triggers)
    )
