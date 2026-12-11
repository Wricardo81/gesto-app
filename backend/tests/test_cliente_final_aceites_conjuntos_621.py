
from datetime import datetime, timezone
import hashlib

import pytest
from sqlalchemy import (
    create_engine,
    event,
    func,
    insert,
    select,
)
from sqlalchemy.pool import StaticPool

from cliente_final_schema_rascunho_616 import (
    metadata_616,
    referencia_contas_616,
    documentos_616,
    consentimentos_616,
)
from cliente_final_imutabilidade_rascunho_618 import (
    instalar_travas_sqlite_618,
)
from cliente_final_aceites_conjuntos_rascunho_621 import (
    AceitesObrigatoriosAusentes621,
    registrar_aceites_obrigatorios_621,
)
from cliente_final_aceite_documental_rascunho_620 import (
    DocumentoNaoElegivel620,
)


DATA = datetime(2026, 12, 1, tzinfo=timezone.utc)
TERMOS = "Termos publicados de teste 621."
POLITICA = "Politica publicada de teste 621."


@pytest.fixture
def ambiente_621():
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    assert engine.dialect.name == "sqlite"
    assert engine.url.database in (None, "", ":memory:")

    @event.listens_for(engine, "connect")
    def habilitar_fk(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.begin() as conexao:
        metadata_616.create_all(bind=conexao)
        instalar_travas_sqlite_618(conexao)
        conexao.execute(
            insert(referencia_contas_616).values(id=1)
        )

        ids = []

        for tipo, conteudo in (
            ("termos_uso", TERMOS),
            ("politica_privacidade", POLITICA),
        ):
            resultado = conexao.execute(
                insert(documentos_616).values(
                    tipo=tipo,
                    versao="v621",
                    hash_sha256=hashlib.sha256(
                        conteudo.encode("utf-8")
                    ).hexdigest(),
                    estado="publicado",
                    publicado_em=DATA,
                )
            )
            ids.append(resultado.inserted_primary_key[0])

    try:
        yield engine, ids
    finally:
        engine.dispose()


def registrar(conexao, ids, **alteracoes):
    argumentos = {
        "conexao": conexao,
        "conta_cliente_id": 1,
        "termos_documento_id": ids[0],
        "termos_versao": "v621",
        "termos_conteudo": TERMOS,
        "politica_documento_id": ids[1],
        "politica_versao": "v621",
        "politica_conteudo": POLITICA,
        "aceite_termos": True,
        "ciencia_privacidade": True,
        "origem": "cadastro_teste_621",
    }

    argumentos.update(alteracoes)

    return registrar_aceites_obrigatorios_621(
        **argumentos
    )


def consultar(engine):
    with engine.connect() as conexao:
        return conexao.execute(
            select(
                consentimentos_616.c.tipo,
                consentimentos_616.c.aceito,
            ).order_by(consentimentos_616.c.id)
        ).all()


def test_621_dois_aceites_confirmados_juntos(
    ambiente_621,
):
    engine, ids = ambiente_621

    with engine.begin() as conexao:
        resultado = registrar(conexao, ids)

    assert resultado["termos_aceite_id"] > 0
    assert resultado["politica_aceite_id"] > 0

    assert consultar(engine) == [
        ("termos_uso", True),
        ("politica_privacidade", True),
    ]


def test_621_aceites_explicitos_sao_obrigatorios(
    ambiente_621,
):
    engine, ids = ambiente_621

    casos = (
        {"aceite_termos": False},
        {"ciencia_privacidade": False},
        {"aceite_termos": 1},
        {"ciencia_privacidade": None},
    )

    for alteracao in casos:
        with pytest.raises(
            AceitesObrigatoriosAusentes621
        ):
            with engine.begin() as conexao:
                registrar(conexao, ids, **alteracao)

    assert consultar(engine) == []


def test_621_falha_no_segundo_aceite_reverte_primeiro(
    ambiente_621,
):
    engine, ids = ambiente_621

    with pytest.raises(
        DocumentoNaoElegivel620,
        match="Conteudo apresentado diverge",
    ):
        with engine.begin() as conexao:
            registrar(
                conexao,
                ids,
                politica_conteudo="Politica adulterada",
            )

    assert consultar(engine) == []

    with engine.begin() as conexao:
        registrar(conexao, ids)

    assert len(consultar(engine)) == 2


def test_621_rollback_do_chamador_reverte_ambos(
    ambiente_621,
):
    engine, ids = ambiente_621

    with pytest.raises(RuntimeError):
        with engine.begin() as conexao:
            registrar(conexao, ids)
            raise RuntimeError("Falha antes do commit")

    assert consultar(engine) == []

    with engine.begin() as conexao:
        registrar(conexao, ids)

    assert len(consultar(engine)) == 2
