"""
Primitivas de verificacao OTP dos clientes do BitsAgenda OS.

Este modulo nao envia mensagens, nao acessa banco de dados
e nao concede autorizacao de consulta.
"""

import hashlib
import hmac
import secrets


def gerar_codigo_otp() -> str:
    """Gera um codigo numerico de seis digitos."""

    return f"{secrets.randbelow(1_000_000):06d}"


def calcular_hash_otp(
    *,
    codigo: str,
    tenant_slug: str,
    telefone: str,
    desafio_id: str,
    chave_secreta: str,
) -> str:
    """Calcula HMAC vinculado ao contexto do desafio."""

    if not (
        isinstance(codigo, str)
        and len(codigo) == 6
        and codigo.isascii()
        and codigo.isdecimal()
    ):
        raise ValueError("Codigo OTP invalido.")

    campos = (
        tenant_slug,
        telefone,
        desafio_id,
        chave_secreta,
    )

    if not all(
        isinstance(campo, str) and campo.strip()
        for campo in campos
    ):
        raise ValueError("Contexto OTP incompleto.")

    # A codificacao com comprimento impede ambiguidade
    # entre combinacoes diferentes de campos.
    partes = (
        "bitsagenda-cliente-otp-v1",
        tenant_slug,
        telefone,
        desafio_id,
        codigo,
    )

    mensagem = b"".join(
        len(parte.encode("utf-8")).to_bytes(4, "big")
        + parte.encode("utf-8")
        for parte in partes
    )

    return hmac.new(
        chave_secreta.encode("utf-8"),
        mensagem,
        hashlib.sha256,
    ).hexdigest()


def verificar_codigo_otp(
    *,
    codigo: str,
    codigo_hash: str,
    tenant_slug: str,
    telefone: str,
    desafio_id: str,
    chave_secreta: str,
) -> bool:
    """Verifica o OTP sem comparacao direta de hashes."""

    if not (
        isinstance(codigo_hash, str)
        and len(codigo_hash) == 64
    ):
        return False

    try:
        esperado = calcular_hash_otp(
            codigo=codigo,
            tenant_slug=tenant_slug,
            telefone=telefone,
            desafio_id=desafio_id,
            chave_secreta=chave_secreta,
        )
    except (ValueError, TypeError):
        return False

    return hmac.compare_digest(
        esperado,
        codigo_hash,
    )

def desafio_otp_pode_ser_verificado(
    *,
    agora,
    expira_em,
    tentativas,
    usado_em=None,
    bloqueado_em=None,
) -> bool:
    """Verifica se o estado do desafio permite conferir o OTP.

    Esta funcao nao valida o codigo nem concede autorizacao.
    O controle atomico de tentativas e uso unico deve ser
    implementado na camada de persistencia.
    """

    from datetime import datetime, timezone

    if not isinstance(agora, datetime):
        return False

    if not isinstance(expira_em, datetime):
        return False

    if agora.tzinfo is None or agora.utcoffset() is None:
        if expira_em.tzinfo is not None and expira_em.utcoffset() is not None:
            return False
    elif expira_em.tzinfo is None or expira_em.utcoffset() is None:
        return False

    if not isinstance(tentativas, int) or isinstance(tentativas, bool):
        return False

    if tentativas < 0 or tentativas >= 5:
        return False

    if usado_em is not None or bloqueado_em is not None:
        return False

    return agora < expira_em

def registrar_tentativa_otp(
    *,
    db,
    tenant_slug,
    desafio_id,
    agora,
) -> bool:
    """Registra atomicamente uma tentativa incorreta de OTP.

    O chamador e responsavel por commit ou rollback.
    """
    from sqlalchemy import case, update
    from models import DesafioVerificacaoCliente

    modelo = DesafioVerificacaoCliente

    comando = (
        update(modelo)
        .where(
            modelo.barbearia_slug == tenant_slug,
            modelo.desafio_id == desafio_id,
            modelo.expira_em > agora,
            modelo.usado_em.is_(None),
            modelo.bloqueado_em.is_(None),
            modelo.tentativas >= 0,
            modelo.tentativas < 5,
        )
        .values(
            tentativas=modelo.tentativas + 1,
            bloqueado_em=case(
                (
                    modelo.tentativas >= 4,
                    agora,
                ),
                else_=modelo.bloqueado_em,
            ),
        )
        .execution_options(synchronize_session=False)
    )

    resultado = db.execute(comando)
    return resultado.rowcount == 1


def consumir_desafio_otp(
    *,
    db,
    tenant_slug,
    desafio_id,
    agora,
) -> bool:
    """Consome atomicamente um desafio elegivel.

    Nao realiza validacao criptografica do codigo OTP.
    Nao concede sessao nem autorizacao ao cliente.
    """
    from sqlalchemy import update
    from models import DesafioVerificacaoCliente

    modelo = DesafioVerificacaoCliente

    comando = (
        update(modelo)
        .where(
            modelo.barbearia_slug == tenant_slug,
            modelo.desafio_id == desafio_id,
            modelo.expira_em > agora,
            modelo.usado_em.is_(None),
            modelo.bloqueado_em.is_(None),
            modelo.tentativas >= 0,
            modelo.tentativas < 5,
        )
        .values(usado_em=agora)
        .execution_options(synchronize_session=False)
    )

    resultado = db.execute(comando)
    return resultado.rowcount == 1

def gerar_token_sessao_cliente() -> str:
    """Gera token opaco com 256 bits de aleatoriedade."""
    import secrets

    return secrets.token_urlsafe(32)


def calcular_hash_sessao_cliente(
    *,
    token,
    tenant_slug,
    chave_secreta,
) -> str:
    """Calcula HMAC-SHA256 do token vinculado ao tenant."""
    import hashlib
    import hmac

    valores = (token, tenant_slug, chave_secreta)

    if any(
        not isinstance(valor, str) or not valor.strip()
        for valor in valores
    ):
        raise ValueError(
            "Parametros da sessao cliente invalidos."
        )

    campos = (
        "bitsagenda-cliente-sessao-v1",
        tenant_slug,
        token,
    )

    mensagem = b"".join(
        len(campo.encode("utf-8")).to_bytes(4, "big")
        + campo.encode("utf-8")
        for campo in campos
    )

    return hmac.new(
        chave_secreta.encode("utf-8"),
        mensagem,
        hashlib.sha256,
    ).hexdigest()


def sessao_cliente_esta_valida(
    *,
    agora,
    expira_em,
    revogado_em=None,
) -> bool:
    """Verifica apenas validade temporal e revogacao."""
    from datetime import datetime

    if not isinstance(agora, datetime):
        return False

    if not isinstance(expira_em, datetime):
        return False

    if revogado_em is not None:
        return False

    if (
        (agora.tzinfo is None)
        != (expira_em.tzinfo is None)
    ):
        return False

    try:
        return agora < expira_em
    except (TypeError, ValueError):
        return False

def criar_sessao_verificada_cliente(
    *,
    db,
    tenant_slug,
    telefone,
    chave_secreta,
    agora,
) -> str:
    """Cria uma sessao interna apos verificacao do OTP.

    O chamador deve garantir que o OTP foi comprovado e
    que o desafio sera consumido na mesma transacao.
    Nao realiza commit nem concede acesso HTTP.
    """
    from datetime import datetime, timedelta
    from models import SessaoVerificadaCliente

    if not isinstance(agora, datetime):
        raise ValueError("Data de criacao invalida.")

    if any(
        not isinstance(valor, str) or not valor.strip()
        for valor in (tenant_slug, telefone, chave_secreta)
    ):
        raise ValueError("Dados da sessao invalidos.")

    token = gerar_token_sessao_cliente()

    token_hash = calcular_hash_sessao_cliente(
        token=token,
        tenant_slug=tenant_slug,
        chave_secreta=chave_secreta,
    )

    sessao = SessaoVerificadaCliente(
        barbearia_slug=tenant_slug,
        telefone_cliente=telefone,
        token_hash=token_hash,
        criado_em=agora,
        expira_em=agora + timedelta(minutes=30),
        revogado_em=None,
    )

    db.add(sessao)

    return token


def validar_sessao_verificada_cliente(
    *,
    db,
    tenant_slug,
    telefone,
    token,
    chave_secreta,
    agora,
) -> bool:
    """Valida token contra sessao persistida e seu escopo."""
    from datetime import datetime
    from models import SessaoVerificadaCliente

    if not isinstance(agora, datetime):
        return False

    if any(
        not isinstance(valor, str) or not valor.strip()
        for valor in (
            tenant_slug,
            telefone,
            token,
            chave_secreta,
        )
    ):
        return False

    token_hash = calcular_hash_sessao_cliente(
        token=token,
        tenant_slug=tenant_slug,
        chave_secreta=chave_secreta,
    )

    sessao = (
        db.query(SessaoVerificadaCliente)
        .filter(
            SessaoVerificadaCliente.barbearia_slug
            == tenant_slug,
            SessaoVerificadaCliente.telefone_cliente
            == telefone,
            SessaoVerificadaCliente.token_hash
            == token_hash,
        )
        .first()
    )

    if sessao is None:
        return False

    return sessao_cliente_esta_valida(
        agora=agora,
        expira_em=sessao.expira_em,
        revogado_em=sessao.revogado_em,
    )

def verificar_otp_e_criar_sessao_cliente(
    *,
    db,
    tenant_slug,
    telefone,
    desafio_id,
    codigo,
    chave_secreta,
    agora,
) -> str | None:
    """Confere OTP, consome desafio e prepara uma sessao.

    Nao realiza commit. O chamador deve confirmar a transacao
    antes de entregar o token ao cliente.

    Tentativas incorretas tambem precisam de commit pelo chamador.
    """
    from datetime import datetime
    from models import DesafioVerificacaoCliente

    if not isinstance(agora, datetime):
        return None

    if any(
        not isinstance(valor, str) or not valor.strip()
        for valor in (
            tenant_slug,
            telefone,
            desafio_id,
            chave_secreta,
        )
    ):
        return None

    desafio = (
        db.query(DesafioVerificacaoCliente)
        .filter(
            DesafioVerificacaoCliente.barbearia_slug
            == tenant_slug,
            DesafioVerificacaoCliente.telefone_cliente
            == telefone,
            DesafioVerificacaoCliente.desafio_id
            == desafio_id,
        )
        .first()
    )

    if desafio is None:
        return None

    if not desafio_otp_pode_ser_verificado(
        agora=agora,
        expira_em=desafio.expira_em,
        tentativas=desafio.tentativas,
        usado_em=desafio.usado_em,
        bloqueado_em=desafio.bloqueado_em,
    ):
        return None

    codigo_correto = verificar_codigo_otp(
        codigo=codigo,
        codigo_hash=desafio.codigo_hash,
        tenant_slug=tenant_slug,
        telefone=telefone,
        desafio_id=desafio_id,
        chave_secreta=chave_secreta,
    )

    if not codigo_correto:
        registrar_tentativa_otp(
            db=db,
            tenant_slug=tenant_slug,
            desafio_id=desafio_id,
            agora=agora,
        )
        return None

    consumido = consumir_desafio_otp(
        db=db,
        tenant_slug=tenant_slug,
        desafio_id=desafio_id,
        agora=agora,
    )

    if not consumido:
        return None

    return criar_sessao_verificada_cliente(
        db=db,
        tenant_slug=tenant_slug,
        telefone=telefone,
        chave_secreta=chave_secreta,
        agora=agora,
    )
