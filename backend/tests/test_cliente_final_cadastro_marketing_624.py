
import pytest

from sqlalchemy import func, select
from sqlalchemy.orm import Session

import cliente_final_cadastro_marketing_seguro_rascunho_624 as modulo

from cliente_final_cadastro_marketing_seguro_rascunho_624 import (
    AutorizacaoMarketingPendente624,
    cadastrar_com_marketing_seguro_624,
)
from cliente_final_consentimento_rascunho_585 import (
    ConsentimentoClienteFinalRascunho585,
)
from cliente_final_schema_rascunho_616 import (
    consentimentos_616,
)

from test_cliente_final_cadastro_transacional_592 import (
    engine,
)
from test_cliente_final_cadastro_integrado_623 import (
    ambiente_623,
    TERMOS,
    POLITICA,
)


@pytest.fixture
def ambiente_624(ambiente_623):
    engine_local, ids = ambiente_623

    with engine_local.begin() as conexao:
        ConsentimentoClienteFinalRascunho585.__table__.create(
            bind=conexao,
            checkfirst=True,
        )

    return engine_local, ids


def cadastrar(engine_local, ids, **alteracoes):
    argumentos = {
        "nome": "Cliente Exemplo 624",
        "email": "cliente624@example.com",
        "senha": "SenhaSegura624!",
        "telefone": "81999999999",
        "termos_documento_id": ids[0],
        "termos_versao": "v623",
        "termos_conteudo": TERMOS,
        "politica_documento_id": ids[1],
        "politica_versao": "v623",
        "politica_conteudo": POLITICA,
        "aceite_termos": True,
        "ciencia_privacidade": True,
        "marketing_autorizado": False,
        "origem": "cadastro_teste_624",
    }
    argumentos.update(alteracoes)

    with Session(engine_local) as db:
        return cadastrar_com_marketing_seguro_624(
            db=db,
            **argumentos,
        )


def totais(engine_local):
    from sqlalchemy import text

    with engine_local.connect() as conexao:
        conta = conexao.execute(
            text("SELECT COUNT(*) FROM contas_clientes_finais")
        ).scalar_one()

        token = conexao.execute(
            text(
                "SELECT COUNT(*) "
                "FROM tokens_confirmacao_email_cliente"
            )
        ).scalar_one()

        documentos = conexao.scalar(
            select(func.count()).select_from(consentimentos_616)
        )

        marketing = conexao.scalar(
            select(func.count()).select_from(
                ConsentimentoClienteFinalRascunho585.__table__
            ).where(
                ConsentimentoClienteFinalRascunho585.tipo
                == "marketing_whatsapp"
            )
        )

    return conta, token, documentos, marketing


def test_624_recusa_marketing_preserva_cadastro(
    ambiente_624,
):
    engine_local, ids = ambiente_624

    resultado = cadastrar(engine_local, ids)

    assert resultado["conta_id"] > 0
    assert resultado["marketing_autorizado"] is False
    assert totais(engine_local) == (1, 1, 2, 1)

    with Session(engine_local) as db:
        registros = db.query(
            ConsentimentoClienteFinalRascunho585
        ).filter_by(
            tipo="marketing_whatsapp",
            conta_cliente_id=resultado["conta_id"],
        ).all()

        assert len(registros) == 1
        assert registros[0].aceito is False


def test_624_autorizacao_positiva_falha_fechado(
    ambiente_624,
):
    engine_local, ids = ambiente_624

    with pytest.raises(
        AutorizacaoMarketingPendente624,
        match="apresentacao comprovada",
    ):
        cadastrar(
            engine_local,
            ids,
            marketing_autorizado=True,
        )

    for valor in (1, None, "true"):
        with pytest.raises(ValueError):
            cadastrar(
                engine_local,
                ids,
                marketing_autorizado=valor,
            )

    assert totais(engine_local) == (0, 0, 0, 0)


def test_624_falha_marketing_reverte_cadastro(
    ambiente_624,
    monkeypatch,
):
    engine_local, ids = ambiente_624

    def simular_falha(**kwargs):
        raise RuntimeError("Falha no historico de marketing")

    with monkeypatch.context() as contexto:
        contexto.setattr(
            modulo,
            "registrar_decisao_marketing",
            simular_falha,
        )

        with pytest.raises(RuntimeError):
            cadastrar(engine_local, ids)

    assert totais(engine_local) == (0, 0, 0, 0)

    cadastrar(engine_local, ids)
    assert totais(engine_local) == (1, 1, 2, 1)


def test_624_falha_documental_nao_grava_marketing(
    ambiente_624,
):
    engine_local, ids = ambiente_624

    from cliente_final_aceite_documental_rascunho_620 import (
        DocumentoNaoElegivel620,
    )

    with pytest.raises(DocumentoNaoElegivel620):
        cadastrar(
            engine_local,
            ids,
            politica_conteudo="Politica adulterada",
        )

    assert totais(engine_local) == (0, 0, 0, 0)
