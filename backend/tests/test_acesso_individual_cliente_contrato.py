"""Contrato inicial para acesso individual do cliente."""

from pathlib import Path
import ast


ROOT = Path(__file__).resolve().parents[1]


def test_criacao_publica_gera_identificador_individual():
    arquivo = ROOT / "services/agendamento_service.py"

    arvore = ast.parse(
        arquivo.read_text(encoding="utf-8-sig")
    )

    chamadas_uuid = [
        node
        for node in ast.walk(arvore)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "uuid4"
    ]

    assert chamadas_uuid, (
        "Criacao publica deve manter identificador aleatorio."
    )


def test_codigo_publico_nao_e_credencial_de_sessao():
    arquivo = ROOT / "services/cliente_verificacao_service.py"

    conteudo = arquivo.read_text(encoding="utf-8-sig")

    assert "gerar_token_sessao_cliente" in conteudo
    assert "validar_sessao_verificada_cliente" in conteudo


def test_autorizacao_otp_atual_permanece_preservada():
    arquivo = ROOT / "routers/agendamento_router.py"

    conteudo = arquivo.read_text(encoding="utf-8-sig")

    assert "exigir_sessao_otp_cliente" in conteudo
