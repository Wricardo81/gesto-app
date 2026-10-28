"""
Testes comportamentais do gerador de checkout Stripe.

BITSAGENDA_STRIPE_TENTATIVA_COMPORTAMENTO_V1

Executa apenas a funcao extraida do router, usando
objetos simulados. Nunca consulta o Stripe real.
"""

import ast
import builtins
from pathlib import Path
from types import SimpleNamespace

import pytest


ROUTER = (
    Path(__file__).resolve().parents[1]
    / "routers"
    / "assinatura_stripe_router.py"
)

arvore = ast.parse(ROUTER.read_text(encoding="utf-8-sig"))

funcao = next(
    n for n in arvore.body
    if isinstance(n, ast.FunctionDef)
    and n.name == "criar_sessao_checkout_stripe"
)


class StripeSimulado:
    def __init__(self):
        self.chamadas = []
        self.checkout = SimpleNamespace(
            Session=SimpleNamespace(create=self.criar)
        )

    def criar(self, **kwargs):
        self.chamadas.append(kwargs)
        return SimpleNamespace(
            id="cs_test_simulado",
            url="https://example.test/checkout",
        )


def preparar_gerador():
    stripe = StripeSimulado()
    ambiente = {"stripe": stripe}

    # Substitui eventuais utilitarios globais de formatacao
    # da metadata por funcoes locais inofensivas.
    for no in ast.walk(funcao):
        if not isinstance(no, ast.Call):
            continue
        if not isinstance(no.func, ast.Name):
            continue

        nome = no.func.id
        if nome in ambiente or hasattr(builtins, nome):
            continue

        if nome == "re":
            continue

        ambiente[nome] = (
            lambda *args, **kwargs:
            str(args[0]) if args else "simulado"
        )

    modulo = ast.Module(body=[funcao], type_ignores=[])
    ast.fix_missing_locations(modulo)

    exec(
        compile(modulo, str(ROUTER), "exec"),
        ambiente,
    )

    return ambiente["criar_sessao_checkout_stripe"], stripe


def empresa(customer="cus_test_123", email="cliente@example.test"):
    return SimpleNamespace(
        id=15,
        slug="barbearia-teste",
        nome="Barbearia Teste",
        stripe_customer_id=customer,
        email=email,
    )


def parametros(barbearia=None, tentativa="tentativa_001"):
    return {
        "barbearia": barbearia or empresa(),
        "price_id": "price_test_123",
        "success_url": "https://example.test/sucesso",
        "cancel_url": "https://example.test/cancelamento",
        "plano_codigo": "essencial",
        "periodicidade": "mensal",
        "tentativa_id": tentativa,
    }


def test_tentativa_nas_duas_metadatas():
    gerar, stripe = preparar_gerador()
    gerar(**parametros())

    assert len(stripe.chamadas) == 1
    payload = stripe.chamadas[0]

    assert payload["metadata"]["tentativa_id"] == "tentativa_001"
    assert (
        payload["subscription_data"]["metadata"]["tentativa_id"]
        == "tentativa_001"
    )


def test_parametros_comerciais_preservados():
    gerar, stripe = preparar_gerador()
    gerar(**parametros())

    payload = stripe.chamadas[0]

    assert payload["mode"] == "subscription"
    assert payload["line_items"] == [
        {"price": "price_test_123", "quantity": 1}
    ]
    assert payload["success_url"] == "https://example.test/sucesso"
    assert payload["cancel_url"] == "https://example.test/cancelamento"


def test_customer_existente_preservado():
    gerar, stripe = preparar_gerador()
    gerar(**parametros())

    payload = stripe.chamadas[0]

    assert payload["customer"] == "cus_test_123"
    assert "customer_email" not in payload


def test_email_utilizado_sem_customer():
    gerar, stripe = preparar_gerador()

    gerar(**parametros(
        barbearia=empresa(customer=None)
    ))

    payload = stripe.chamadas[0]

    assert "customer" not in payload
    assert payload["customer_email"] == "cliente@example.test"


def test_chamada_legada_sem_tentativa():
    gerar, stripe = preparar_gerador()

    dados = parametros()
    dados.pop("tentativa_id")

    gerar(**dados)

    assert len(stripe.chamadas) == 1

    payload = stripe.chamadas[0]
    assert "tentativa_id" not in payload["metadata"]
    assert (
        "tentativa_id"
        not in payload["subscription_data"]["metadata"]
    )


@pytest.mark.parametrize(
    "invalido",
    [
        "",
        " ",
        "tentativa invalida",
        "tentativa/001",
        "x" * 65,
        123,
        True,
    ],
)
def test_tentativa_invalida_nao_chama_stripe(invalido):
    gerar, stripe = preparar_gerador()

    with pytest.raises(ValueError):
        gerar(**parametros(tentativa=invalido))

    assert stripe.chamadas == []


def test_gerador_nao_envia_chave_implicitamente():
    gerar, stripe = preparar_gerador()
    gerar(**parametros())

    assert len(stripe.chamadas) == 1
    assert "idempotency_key" not in stripe.chamadas[0]

# BITSAGENDA_STRIPE_IDEMPOTENCY_OPTION_TESTES_V1

def test_idempotency_key_encaminhada_ao_stripe():
    gerar, stripe = preparar_gerador()
    dados = parametros()

    chave = chave_valida()
    dados["idempotency_key"] = chave

    gerar(**dados)

    assert len(stripe.chamadas) == 1

    payload = stripe.chamadas[0]

    assert payload["idempotency_key"] == chave
    assert payload["metadata"]["tentativa_id"] == "tentativa_001"
    assert (
        payload["subscription_data"]["metadata"]["tentativa_id"]
        == "tentativa_001"
    )

    assert "idempotency_key" not in payload["metadata"]
    assert (
        "idempotency_key"
        not in payload["subscription_data"]["metadata"]
    )


def test_chamada_legada_nao_envia_idempotencia():
    gerar, stripe = preparar_gerador()

    gerar(**parametros())

    assert len(stripe.chamadas) == 1
    assert "idempotency_key" not in stripe.chamadas[0]


@pytest.mark.parametrize(
    "invalido",
    [
        "",
        " ",
        "chave_invalida",
        "bitsagenda-checkout-v1-" + "a" * 63,
        "bitsagenda-checkout-v1-" + "a" * 65,
        "bitsagenda-checkout-v1-" + "A" * 64,
        "bitsagenda-checkout-v1-" + "g" * 64,
        123,
        True,
    ],
)
def test_idempotencia_invalida_nao_chama_stripe(invalido):
    gerar, stripe = preparar_gerador()
    dados = parametros()

    dados["idempotency_key"] = invalido

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_idempotencia_preserva_parametros_comerciais():
    gerar, stripe = preparar_gerador()
    dados = parametros()

    dados["idempotency_key"] = (
        chave_valida()
    )

    gerar(**dados)

    payload = stripe.chamadas[0]

    assert payload["mode"] == "subscription"
    assert payload["line_items"] == [
        {"price": "price_test_123", "quantity": 1}
    ]
    assert payload["success_url"] == (
        "https://example.test/sucesso"
    )
    assert payload["cancel_url"] == (
        "https://example.test/cancelamento"
    )
    assert payload["customer"] == "cus_test_123"


def test_idempotencia_preserva_customer_email():
    gerar, stripe = preparar_gerador()

    dados = parametros(
        barbearia=empresa(customer=None)
    )

    dados["idempotency_key"] = (
        chave_valida()
    )

    gerar(**dados)

    payload = stripe.chamadas[0]

    assert payload["customer_email"] == (
        "cliente@example.test"
    )
    assert "customer" not in payload


def test_tentativa_opcional_continua_funcionando():
    gerar, stripe = preparar_gerador()
    dados = parametros()

    dados.pop("tentativa_id")

    gerar(**dados)

    payload = stripe.chamadas[0]

    assert "tentativa_id" not in payload["metadata"]
    assert "idempotency_key" not in payload

# BITSAGENDA_STRIPE_CHAVE_VINCULADA_TESTES_V1

def chave_valida(empresa_id=15, tentativa="tentativa_001"):
    import hashlib

    identificador = (
        "bitsagenda:stripe:checkout:create:v1:"
        f"{empresa_id}:{tentativa}"
    )

    resumo = hashlib.sha256(
        identificador.encode("utf-8")
    ).hexdigest()

    return f"bitsagenda-checkout-v1-{resumo}"


def test_chave_deterministica_aceita():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()

    gerar(**dados)

    assert len(stripe.chamadas) == 1
    assert stripe.chamadas[0]["idempotency_key"] == chave_valida()


def test_chave_de_outra_empresa_bloqueada():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida(empresa_id=16)

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_chave_de_outra_tentativa_bloqueada():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida(
        tentativa="tentativa_002"
    )

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_chave_sem_tentativa_bloqueada():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados.pop("tentativa_id")
    dados["idempotency_key"] = chave_valida()

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_checkout_legado_sem_chave_nem_tentativa():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados.pop("tentativa_id")

    gerar(**dados)

    assert len(stripe.chamadas) == 1
    assert "idempotency_key" not in stripe.chamadas[0]
    assert "tentativa_id" not in stripe.chamadas[0]["metadata"]


@pytest.mark.parametrize("empresa_id", [None, 0, -1, True])
def test_empresa_invalida_com_chave_bloqueada(empresa_id):
    gerar, stripe = preparar_gerador()
    dados = parametros()

    dados["barbearia"].id = empresa_id
    dados["idempotency_key"] = chave_valida()

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_chave_e_metadata_nao_alteram_customer():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()

    gerar(**dados)

    payload = stripe.chamadas[0]

    assert payload["customer"] == "cus_test_123"
    assert payload["metadata"]["tentativa_id"] == "tentativa_001"
    assert payload["subscription_data"]["metadata"][
        "tentativa_id"
    ] == "tentativa_001"

# BITSAGENDA_IDENTIDADE_PAYLOAD_REAL_V1

def _carregar_contratos_identidade():
    import importlib.util

    raiz = Path(__file__).resolve().parents[1] / "services"

    arquivos = {
        "payload": "stripe_checkout_payload_completo.py",
        "chave": "stripe_checkout_idempotencia.py",
        "conferencia": "stripe_checkout_reserva_conferencia.py",
    }

    contratos = {}

    for nome, arquivo in arquivos.items():
        caminho = raiz / arquivo

        especificacao = importlib.util.spec_from_file_location(
            "teste_contrato_" + nome,
            caminho,
        )

        assert especificacao is not None
        assert especificacao.loader is not None

        modulo = importlib.util.module_from_spec(especificacao)
        especificacao.loader.exec_module(modulo)
        contratos[nome] = modulo

    return contratos


def _payload_gerado(**alteracoes):
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados.update(alteracoes)

    gerar(**dados)

    assert len(stripe.chamadas) == 1
    return stripe.chamadas[0]


def test_payload_real_produz_fingerprint_deterministico():
    contratos = _carregar_contratos_identidade()
    fingerprint = (
        contratos["payload"].gerar_fingerprint_payload_checkout
    )

    primeiro = _payload_gerado()
    segundo = _payload_gerado()

    resumo_a = fingerprint(parametros_checkout=primeiro)
    resumo_b = fingerprint(parametros_checkout=segundo)

    assert resumo_a == resumo_b
    assert len(resumo_a) == 64
    assert all(caractere in "0123456789abcdef" for caractere in resumo_a)


def test_customer_diferente_altera_fingerprint():
    contratos = _carregar_contratos_identidade()
    fingerprint = (
        contratos["payload"].gerar_fingerprint_payload_checkout
    )

    com_customer = _payload_gerado()
    com_email = _payload_gerado(
        barbearia=empresa(customer=None)
    )

    assert "customer" in com_customer
    assert "customer_email" in com_email

    assert fingerprint(
        parametros_checkout=com_customer
    ) != fingerprint(
        parametros_checkout=com_email
    )


def test_price_diferente_altera_fingerprint():
    contratos = _carregar_contratos_identidade()
    fingerprint = (
        contratos["payload"].gerar_fingerprint_payload_checkout
    )

    primeiro = _payload_gerado()
    segundo = _payload_gerado(price_id="price_test_456")

    assert fingerprint(
        parametros_checkout=primeiro
    ) != fingerprint(
        parametros_checkout=segundo
    )


def test_url_diferente_altera_fingerprint():
    contratos = _carregar_contratos_identidade()
    fingerprint = (
        contratos["payload"].gerar_fingerprint_payload_checkout
    )

    primeiro = _payload_gerado()
    segundo = _payload_gerado(
        success_url="https://example.test/outro-sucesso"
    )

    assert fingerprint(
        parametros_checkout=primeiro
    ) != fingerprint(
        parametros_checkout=segundo
    )


def test_mesma_tentativa_mantem_chave_mas_nao_payload():
    contratos = _carregar_contratos_identidade()

    gerar_chave = (
        contratos["chave"].gerar_chave_idempotencia_checkout
    )
    fingerprint = (
        contratos["payload"].gerar_fingerprint_payload_checkout
    )

    chave = gerar_chave(
        barbearia_id=15,
        tentativa_id="tentativa_001",
    )

    assert chave == chave_valida()

    primeiro = _payload_gerado()
    segundo = _payload_gerado(
        barbearia=empresa(customer=None)
    )

    assert fingerprint(
        parametros_checkout=primeiro
    ) != fingerprint(
        parametros_checkout=segundo
    )

    # Mesma chave nao autoriza enviar o segundo payload.


def test_reserva_existente_com_payload_alterado_bloqueia():
    contratos = _carregar_contratos_identidade()

    fingerprint = (
        contratos["payload"].gerar_fingerprint_payload_checkout
    )

    conferir = (
        contratos["conferencia"].conferir_reserva_checkout_existente
    )

    resumo_original = fingerprint(
        parametros_checkout=_payload_gerado()
    )

    resumo_alterado = fingerprint(
        parametros_checkout=_payload_gerado(
            barbearia=empresa(customer=None)
        )
    )

    reserva = SimpleNamespace(
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint=resumo_original,
        estado="reservado",
        stripe_checkout_session_id=None,
    )

    assert conferir(
        reserva=reserva,
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint=resumo_alterado,
    ) == "bloquear"


def test_reserva_compativel_nao_significa_nova_criacao():
    contratos = _carregar_contratos_identidade()

    fingerprint = (
        contratos["payload"].gerar_fingerprint_payload_checkout
    )

    conferir = (
        contratos["conferencia"].conferir_reserva_checkout_existente
    )

    resumo = fingerprint(
        parametros_checkout=_payload_gerado()
    )

    reserva = SimpleNamespace(
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint=resumo,
        estado="reservado",
        stripe_checkout_session_id=None,
    )

    decisao = conferir(
        reserva=reserva,
        barbearia_id=15,
        tentativa_id="tentativa_001",
        payload_fingerprint=resumo,
    )

    assert decisao == "reutilizacao_compativel"
    assert decisao != "reserva_conquistada"


def test_metadata_conflictante_e_rejeitada():
    contratos = _carregar_contratos_identidade()

    preparar = (
        contratos["payload"].preparar_payload_checkout_tentativa
    )

    payload = _payload_gerado()

    with pytest.raises(ValueError):
        preparar(
            parametros_checkout=payload,
            tentativa_id="outra_tentativa",
        )


def test_payload_completo_nao_e_mutado_pelo_preparador():
    contratos = _carregar_contratos_identidade()

    preparar = (
        contratos["payload"].preparar_payload_checkout_tentativa
    )

    payload = _payload_gerado()
    copia = preparar(
        parametros_checkout=payload,
        tentativa_id="tentativa_001",
    )

    assert copia == payload
    assert copia is not payload
    assert copia["metadata"] is not payload["metadata"]


def test_gerador_identidade_separada_por_fluxo():
    arvore_atual = ast.parse(
        ROUTER.read_text(encoding="utf-8-sig")
    )
    central = next(
        n for n in arvore_atual.body
        if isinstance(n, ast.FunctionDef)
        and n.name == "criar_checkout_stripe_para_barbearia"
    )
    ramo = next(
        n for n in central.body
        if isinstance(n, ast.If)
        and "stripe_checkout_reserva_ativa" in ast.unparse(n.test)
    )

    def chamadas(corpo):
        return [
            n for n in ast.walk(
                ast.Module(body=corpo, type_ignores=[])
            )
            if isinstance(n, ast.Call)
            and ast.unparse(n.func) == "criar_sessao_checkout_stripe"
        ]

    protegidas = chamadas(ramo.body)
    legadas = chamadas(ramo.orelse)

    def preview(chamada):
        return any(
            k.arg == "retornar_parametros"
            and isinstance(k.value, ast.Constant)
            and k.value.value is True
            for k in chamada.keywords
        )

    preparacoes = [c for c in protegidas if preview(c)]
    criacoes = [c for c in protegidas if not preview(c)]

    assert len(preparacoes) == 2
    assert len(criacoes) == 1
    assert len(legadas) == 2

    for chamada in protegidas:
        assert "tentativa_id" in {
            k.arg for k in chamada.keywords
        }

    for chamada in criacoes:
        assert "idempotency_key" in {
            k.arg for k in chamada.keywords
        }

    for chamada in legadas:
        nomes = {k.arg for k in chamada.keywords}
        assert "tentativa_id" not in nomes
        assert "idempotency_key" not in nomes


# BITSAGENDA_FINGERPRINT_ENVIADO_V2

def _fingerprint_checkout_simulado(payload):
    contratos = _carregar_contratos_identidade()
    return (
        contratos["payload"].gerar_fingerprint_payload_checkout(
            parametros_checkout=payload
        )
    )


def test_fingerprint_correto_autoriza_stripe_simulado():
    esperado = _fingerprint_checkout_simulado(
        _payload_gerado()
    )

    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()
    dados["payload_fingerprint_esperado"] = esperado

    gerar(**dados)

    assert len(stripe.chamadas) == 1
    assert stripe.chamadas[0]["customer"] == "cus_test_123"
    assert "payload_fingerprint_esperado" not in stripe.chamadas[0]


def test_fingerprint_customer_divergente_impede_stripe():
    esperado = _fingerprint_checkout_simulado(
        _payload_gerado(
            barbearia=empresa(customer=None)
        )
    )

    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()
    dados["payload_fingerprint_esperado"] = esperado

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_fingerprint_preco_divergente_impede_stripe():
    esperado = _fingerprint_checkout_simulado(
        _payload_gerado(price_id="price_test_456")
    )

    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()
    dados["payload_fingerprint_esperado"] = esperado

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_fingerprint_url_divergente_impede_stripe():
    esperado = _fingerprint_checkout_simulado(
        _payload_gerado(
            success_url="https://example.test/alterado"
        )
    )

    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()
    dados["payload_fingerprint_esperado"] = esperado

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


@pytest.mark.parametrize(
    "invalido",
    ["", "x" * 63, "X" * 64, "g" * 64, 123, True],
)
def test_fingerprint_malformado_impede_stripe(invalido):
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()
    dados["payload_fingerprint_esperado"] = invalido

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_fingerprint_sem_idempotencia_impede_stripe():
    esperado = _fingerprint_checkout_simulado(
        _payload_gerado()
    )

    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["payload_fingerprint_esperado"] = esperado

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_fingerprint_sem_tentativa_impede_stripe():
    esperado = _fingerprint_checkout_simulado(
        _payload_gerado()
    )

    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados.pop("tentativa_id")
    dados["idempotency_key"] = chave_valida()
    dados["payload_fingerprint_esperado"] = esperado

    with pytest.raises(ValueError):
        gerar(**dados)

    assert stripe.chamadas == []


def test_checkout_legado_sem_fingerprint_continua():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados.pop("tentativa_id")

    gerar(**dados)

    assert len(stripe.chamadas) == 1
    assert "idempotency_key" not in stripe.chamadas[0]

# BITSAGENDA_PAYLOAD_PREFLIGHT_V1

def test_preflight_nao_chama_stripe():
    gerar, stripe = preparar_gerador()
    payload = gerar(
        **parametros(),
        retornar_parametros=True,
    )

    assert stripe.chamadas == []
    assert payload["mode"] == "subscription"
    assert payload["customer"] == "cus_test_123"
    assert payload["metadata"]["tentativa_id"] == "tentativa_001"


def test_preflight_igual_ao_payload_enviado():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()

    preparado = gerar(
        **dados, retornar_parametros=True
    )
    assert stripe.chamadas == []

    gerar(**dados)

    assert len(stripe.chamadas) == 1
    assert preparado == stripe.chamadas[0]


def test_preflight_customer_email():
    gerar, stripe = preparar_gerador()
    dados = parametros(
        barbearia=empresa(customer=None)
    )
    payload = gerar(
        **dados, retornar_parametros=True
    )

    assert stripe.chamadas == []
    assert "customer" not in payload
    assert payload["customer_email"] == "cliente@example.test"


def test_preflight_fingerprint_correto():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()

    preparado = gerar(
        **dados, retornar_parametros=True
    )
    comercial = {
        k: v for k, v in preparado.items()
        if k != "idempotency_key"
    }
    resumo = _fingerprint_checkout_simulado(comercial)

    verificado = gerar(
        **dados,
        payload_fingerprint_esperado=resumo,
        retornar_parametros=True,
    )

    assert verificado == preparado
    assert stripe.chamadas == []


def test_preflight_fingerprint_divergente_bloqueia():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()

    with pytest.raises(ValueError):
        gerar(
            **dados,
            payload_fingerprint_esperado="0" * 64,
            retornar_parametros=True,
        )

    assert stripe.chamadas == []


def test_preflight_rejeita_chave_outra_empresa():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida(empresa_id=99)

    with pytest.raises(ValueError):
        gerar(
            **dados, retornar_parametros=True
        )

    assert stripe.chamadas == []


def test_preflight_retorna_copia_independente():
    gerar, stripe = preparar_gerador()
    dados = parametros()

    primeiro = gerar(
        **dados, retornar_parametros=True
    )
    primeiro["metadata"]["tentativa_id"] = "alterado"
    primeiro["line_items"][0]["quantity"] = 99

    segundo = gerar(
        **dados, retornar_parametros=True
    )

    assert segundo["metadata"]["tentativa_id"] == "tentativa_001"
    assert segundo["line_items"][0]["quantity"] == 1
    assert stripe.chamadas == []


def test_preflight_checkout_legado():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados.pop("tentativa_id")

    payload = gerar(
        **dados, retornar_parametros=True
    )

    assert stripe.chamadas == []
    assert "tentativa_id" not in payload["metadata"]
    assert "idempotency_key" not in payload


def test_modo_normal_ainda_cria_sessao():
    gerar, stripe = preparar_gerador()
    dados = parametros()
    dados["idempotency_key"] = chave_valida()

    resposta = gerar(**dados)

    assert len(stripe.chamadas) == 1
    assert resposta.id == "cs_test_simulado"
