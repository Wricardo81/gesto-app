
from dataclasses import replace

import pytest

from cliente_final_documentos_rascunho_594 import (
    criar_rascunho,
    validar_documentos_cadastro,
)


TEXTO_TERMOS = "DOCUMENTO FICTICIO DE TESTE - TERMOS."
TEXTO_POLITICA = "DOCUMENTO FICTICIO DE TESTE - POLITICA."


def documentos():
    termos = criar_rascunho(
        "termos_uso",
        "rascunho-594",
        TEXTO_TERMOS,
    )

    politica = criar_rascunho(
        "politica_privacidade",
        "rascunho-594",
        TEXTO_POLITICA,
    )

    return termos, politica


def validar(termos, politica, **alteracoes):
    dados = {
        "termos": termos,
        "conteudo_termos": TEXTO_TERMOS,
        "politica": politica,
        "conteudo_politica": TEXTO_POLITICA,
    }

    dados.update(alteracoes)

    return validar_documentos_cadastro(**dados)


def test_594_rascunhos_bloqueados():
    termos, politica = documentos()

    with pytest.raises(ValueError):
        validar(termos, politica)


def test_594_versoes_publicadas_simuladas():
    termos, politica = documentos()

    # Publicacao apenas simulada neste teste.
    termos = replace(termos, estado="publicado")
    politica = replace(politica, estado="publicado")

    resultado = validar(termos, politica)

    assert resultado["versao_termos"] == "rascunho-594"
    assert resultado["versao_politica"] == "rascunho-594"
    assert len(resultado["hash_termos"]) == 64
    assert len(resultado["hash_politica"]) == 64


def test_594_conteudo_modificado_bloqueado():
    termos, politica = documentos()

    termos = replace(termos, estado="publicado")
    politica = replace(politica, estado="publicado")

    with pytest.raises(ValueError):
        validar(
            termos,
            politica,
            conteudo_termos="TEXTO MODIFICADO",
        )


def test_594_tipo_trocado_bloqueado():
    termos, politica = documentos()

    termos = replace(termos, estado="publicado")
    politica = replace(politica, estado="publicado")

    with pytest.raises(ValueError):
        validar(
            politica,
            termos,
        )
