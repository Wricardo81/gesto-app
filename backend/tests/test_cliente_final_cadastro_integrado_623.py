
from datetime import datetime, timezone
import hashlib

import pytest
from sqlalchemy import (
    func,
    insert,
    select,
)
from sqlalchemy.orm import Session

import cliente_final_cadastro_integrado_rascunho_623 as modulo

from cliente_final_cadastro_integrado_rascunho_623 import (
    cadastrar_integrado_623,
)
from cliente_final_schema_rascunho_616 import (
    documentos_616,
    consentimentos_616,
)
from cliente_final_imutabilidade_rascunho_618 import (
    instalar_travas_sqlite_618,
)
from cliente_final_aceite_documental_rascunho_620 import (
    DocumentoNaoElegivel620,
)

from test_cliente_final_cadastro_transacional_592 import (
    engine,
)


TERMOS = "Termos publicados de teste 623."
POLITICA = "Politica publicada de teste 623."
DATA = datetime(2026, 12, 1, tzinfo=timezone.utc)


@pytest.fixture
def ambiente_623(engine):
    assert engine.dialect.name == "sqlite"

    from sqlalchemy import inspect
    inspetor = inspect(engine)

    assert inspetor.has_table("contas_clientes_finais")
    assert inspetor.has_table("tokens_confirmacao_email_cliente")

    with engine.begin() as conexao:
        documentos_616.create(bind=conexao, checkfirst=True)
        consentimentos_616.create(bind=conexao, checkfirst=True)
        instalar_travas_sqlite_618(conexao)

        ids = []

        for tipo, conteudo in (
            ("termos_uso", TERMOS),
            ("politica_privacidade", POLITICA),
        ):
            resultado = conexao.execute(
                insert(documentos_616).values(
                    tipo=tipo,
                    versao="v623",
                    hash_sha256=hashlib.sha256(
                        conteudo.encode("utf-8")
                    ).hexdigest(),
                    estado="publicado",
                    publicado_em=DATA,
                )
            )
            ids.append(resultado.inserted_primary_key[0])

    return engine, ids


def cadastrar(engine, ids, **alteracoes):
    argumentos = {
        "nome": "Cliente Exemplo 623",
        "email": "cliente623@example.com",
        "senha": "SenhaSegura623!",
        "telefone": "81999999999",
        "termos_documento_id": ids[0],
        "termos_versao": "v623",
        "termos_conteudo": TERMOS,
        "politica_documento_id": ids[1],
        "politica_versao": "v623",
        "politica_conteudo": POLITICA,
        "aceite_termos": True,
        "ciencia_privacidade": True,
        "origem": "cadastro_teste_623",
    }

    argumentos.update(alteracoes)

    with Session(engine) as db:
        return cadastrar_integrado_623(
            db=db,
            **argumentos,
        )


def totais(engine):
    from sqlalchemy import text

    nomes = (
        "contas_clientes_finais",
        "tokens_confirmacao_email_cliente",
        "cliente_final_consentimentos",
    )

    with engine.connect() as conexao:
        return tuple(
            conexao.execute(
                text("SELECT COUNT(*) FROM " + nome)
            ).scalar_one()
            for nome in nomes
        )


def test_623_conta_token_e_aceites_confirmados(
    ambiente_623,
):
    engine, ids = ambiente_623

    resultado = cadastrar(engine, ids)

    assert resultado["conta_id"] > 0
    assert resultado["email_confirmado"] is False
    assert resultado["confirmacao_solicitada"] is True

    assert totais(engine) == (1, 1, 2)

    with engine.connect() as conexao:
        registros = conexao.execute(
            select(
                consentimentos_616.c.conta_cliente_id,
                consentimentos_616.c.tipo,
            ).order_by(consentimentos_616.c.id)
        ).all()

    assert registros == [
        (resultado["conta_id"], "termos_uso"),
        (resultado["conta_id"], "politica_privacidade"),
    ]


def test_623_falha_na_politica_reverte_tudo(
    ambiente_623,
):
    engine, ids = ambiente_623

    with pytest.raises(DocumentoNaoElegivel620):
        cadastrar(
            engine,
            ids,
            politica_conteudo="Texto adulterado",
        )

    assert totais(engine) == (0, 0, 0)


def test_623_flags_invalidas_nao_criam_conta(
    ambiente_623,
):
    engine, ids = ambiente_623

    for alteracoes in (
        {"aceite_termos": False},
        {"ciencia_privacidade": None},
    ):
        with pytest.raises(ValueError):
            cadastrar(engine, ids, **alteracoes)

    assert totais(engine) == (0, 0, 0)


def test_623_falha_apos_token_reverte_tudo(
    ambiente_623,
    monkeypatch,
):
    engine, ids = ambiente_623

    def falhar_aceites(**kwargs):
        raise RuntimeError("Falha simulada apos token")

    with monkeypatch.context() as contexto:
        contexto.setattr(
            modulo,
            "registrar_aceites_obrigatorios_621",
            falhar_aceites,
        )

        with pytest.raises(RuntimeError):
            cadastrar(engine, ids)

    assert totais(engine) == (0, 0, 0)

    resultado = cadastrar(engine, ids)

    assert resultado["conta_id"] > 0
    assert totais(engine) == (1, 1, 2)
