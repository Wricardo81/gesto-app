"""Autenticacao HTTP exclusiva do cliente final."""

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)
from pydantic import BaseModel, EmailStr
from sqlalchemy.orm import Session

from database import SessaoLocal
from security import SECRET_KEY
from services.conta_cliente_final_service import (
    normalizar_email_cliente,
)
from services.limite_login_cliente_final_service import (
    gerar_chave_limite_conta,
)
from services.controle_login_cliente_final_db import (
    registrar_tentativa_login,
    limpar_tentativas_login,
)

from services.login_cliente_final_service import (
    autenticar_cliente_final,
    validar_sessao_cliente_final,
    CredenciaisClienteInvalidas,
)


router = APIRouter(
    prefix="/api/cliente-final",
    tags=["Cliente Final - Autenticacao"],
)

bearer_cliente = HTTPBearer(auto_error=False)


def get_db_cliente_final():
    db = SessaoLocal()

    try:
        yield db
    finally:
        db.close()


class LoginClienteFinalEntrada(BaseModel):
    email: EmailStr
    senha: str


@router.post("/login")
def login_cliente_final(
    dados: LoginClienteFinalEntrada,
    db: Session = Depends(get_db_cliente_final),
):
    email_normalizado = normalizar_email_cliente(
        str(dados.email)
    )

    chave = gerar_chave_limite_conta(
        email=email_normalizado,
        chave_secreta=SECRET_KEY,
    )

    limite = registrar_tentativa_login(
        db=db,
        chave_hash=chave,
    )

    if not limite["permitido"]:
        raise HTTPException(
            status_code=429,
            detail=(
                "Muitas tentativas de acesso. "
                "Tente novamente mais tarde."
            ),
        )

    try:
        resultado = autenticar_cliente_final(
            db=db,
            email=email_normalizado,
            senha=dados.senha,
        )
    except CredenciaisClienteInvalidas:
        raise HTTPException(
            status_code=401,
            detail="Credenciais invalidas.",
        ) from None

    limpar_tentativas_login(
        db=db,
        chave_hash=chave,
    )

    return resultado


@router.get("/me")
def obter_conta_cliente_final(
    credenciais: HTTPAuthorizationCredentials | None = Depends(
        bearer_cliente
    ),
    db: Session = Depends(get_db_cliente_final),
):
    if credenciais is None:
        raise HTTPException(
            status_code=401,
            detail="Autenticacao obrigatoria.",
        )

    try:
        conta = validar_sessao_cliente_final(
            db=db,
            token=credenciais.credentials,
        )
    except (CredenciaisClienteInvalidas, HTTPException):
        raise HTTPException(
            status_code=401,
            detail="Sessao invalida.",
        ) from None

    return {
        "id": conta.id,
        "nome": conta.nome,
        "email": conta.email,
        "telefone": conta.telefone,
        "email_confirmado": (
            conta.email_confirmado_em is not None
        ),
    }


from services.confirmacao_email_cliente_service import (
    confirmar_email_cliente,
)


class ConfirmacaoEmailClienteEntrada(BaseModel):
    token: str


@router.post("/confirmar-email")
def confirmar_email_cliente_final_http(
    dados: ConfirmacaoEmailClienteEntrada,
    db: Session = Depends(get_db_cliente_final),
):
    confirmado = confirmar_email_cliente(
        db=db,
        token=dados.token,
    )

    if not confirmado:
        raise HTTPException(
            status_code=400,
            detail="Link invalido, expirado ou ja utilizado.",
        )

    return {
        "email_confirmado": True,
        "mensagem": "E-mail confirmado com sucesso.",
    }


from pydantic import Field
from settings import settings

from services.cadastro_cliente_final_fluxo_service import (
    cadastrar_cliente_e_solicitar_confirmacao,
    ErroEnvioConfirmacaoCliente,
)
from services.conta_cliente_final_service import (
    validar_dados_conta_cliente,
)


def obter_url_confirmacao_cliente():
    return getattr(
        settings,
        "cliente_final_confirmacao_base_url",
        None,
    )


from pydantic import field_validator


class CadastroClienteFinalEntrada(BaseModel):
    nome: str = Field(min_length=2, max_length=160)
    email: EmailStr
    senha: str = Field(min_length=12, max_length=72)
    telefone: str = Field(min_length=1)

    @field_validator("telefone")
    @classmethod
    def validar_telefone_cadastro(cls, valor: str) -> str:
        digitos = "".join(
            caractere
            for caractere in valor
            if caractere in "0123456789"
        )

        if not 10 <= len(digitos) <= 13:
            raise ValueError(
                "Informe um telefone com 10 a 13 digitos."
            )

        return valor


RESPOSTA_CADASTRO_CLIENTE = {
    "mensagem": (
        "Se o cadastro puder ser processado, "
        "enviaremos as instrucoes de confirmacao por e-mail."
    )
}


@router.post("/cadastro", status_code=202)
def cadastrar_cliente_final_http(
    dados: CadastroClienteFinalEntrada,
    db: Session = Depends(get_db_cliente_final),
    base_url: str | None = Depends(obter_url_confirmacao_cliente),
):
    try:
        validar_dados_conta_cliente(
            nome=dados.nome,
            email=str(dados.email),
            senha=dados.senha,
            telefone=dados.telefone,
        )
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Dados de cadastro invalidos.",
        ) from None

    if not base_url:
        raise HTTPException(
            status_code=503,
            detail="Cadastro temporariamente indisponivel.",
        )

    try:
        cadastrar_cliente_e_solicitar_confirmacao(
            db=db,
            nome=dados.nome,
            email=str(dados.email),
            senha=dados.senha,
            telefone=dados.telefone,
            base_url_confirmacao=base_url,
        )
    except (ValueError, ErroEnvioConfirmacaoCliente):
        pass

    return RESPOSTA_CADASTRO_CLIENTE.copy()


from services.reenvio_confirmacao_cliente_service import (
    solicitar_reenvio_confirmacao_cliente,
)


class ReenvioConfirmacaoClienteEntrada(BaseModel):
    email: EmailStr


@router.post("/reenviar-confirmacao", status_code=202)
def reenviar_confirmacao_cliente_final_http(
    dados: ReenvioConfirmacaoClienteEntrada,
    db: Session = Depends(get_db_cliente_final),
    base_url: str | None = Depends(obter_url_confirmacao_cliente),
):
    if not base_url:
        raise HTTPException(
            status_code=503,
            detail="Confirmacao temporariamente indisponivel.",
        )

    return solicitar_reenvio_confirmacao_cliente(
        db=db,
        email=str(dados.email),
        base_url_confirmacao=base_url,
    )


from services.solicitacao_recuperacao_cliente_final_service import (
    solicitar_recuperacao_senha_cliente,
)
from services.recuperacao_senha_cliente_final_service import (
    redefinir_senha_cliente,
)


def obter_url_recuperacao_cliente():
    return getattr(
        settings,
        "cliente_final_recuperacao_base_url",
        None,
    )


class SolicitacaoRecuperacaoClienteEntrada(BaseModel):
    email: EmailStr


class RedefinicaoSenhaClienteEntrada(BaseModel):
    token: str = Field(min_length=1, max_length=256)
    nova_senha: str = Field(min_length=12, max_length=72)


@router.post("/solicitar-recuperacao", status_code=202)
def solicitar_recuperacao_cliente_final_http(
    dados: SolicitacaoRecuperacaoClienteEntrada,
    db: Session = Depends(get_db_cliente_final),
    base_url: str | None = Depends(obter_url_recuperacao_cliente),
):
    if not base_url:
        raise HTTPException(
            status_code=503,
            detail="Recuperacao temporariamente indisponivel.",
        )

    return solicitar_recuperacao_senha_cliente(
        db=db,
        email=str(dados.email),
        base_url_recuperacao=base_url,
    )


@router.post("/redefinir-senha")
def redefinir_senha_cliente_final_http(
    dados: RedefinicaoSenhaClienteEntrada,
    db: Session = Depends(get_db_cliente_final),
):
    try:
        resultado = redefinir_senha_cliente(
            db=db,
            token=dados.token,
            nova_senha=dados.nova_senha,
        )
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Nova senha invalida.",
        ) from None

    if not resultado:
        raise HTTPException(
            status_code=400,
            detail="Link invalido, expirado ou ja utilizado.",
        )

    return {
        "senha_redefinida": True,
        "mensagem": "Senha atualizada com sucesso.",
    }


from services.vinculo_conta_agendamento_service import (
    VinculoNaoAutorizado,
    SessaoVinculoInvalida,
    vincular_agendamento_a_conta,
)


def obter_chave_vinculacao_cliente():
    """Chave obtida apenas da configuracao do servidor."""
    return getattr(
        settings,
        "cliente_acesso_individual_secret_key",
        None,
    )


class VinculacaoAgendamentoClienteEntrada(BaseModel):
    tenant_slug: str = Field(min_length=1, max_length=160)
    codigo_publico: str = Field(min_length=1, max_length=160)
    credencial_individual: str = Field(
        min_length=1,
        max_length=4096,
    )


@router.post("/vincular-agendamento")
def vincular_agendamento_cliente_final_http(
    dados: VinculacaoAgendamentoClienteEntrada,
    credenciais: HTTPAuthorizationCredentials | None = Depends(
        bearer_cliente
    ),
    db: Session = Depends(get_db_cliente_final),
    chave_secreta: str | None = Depends(
        obter_chave_vinculacao_cliente
    ),
):
    if credenciais is None or not credenciais.credentials:
        raise HTTPException(
            status_code=401,
            detail="Autenticacao necessaria.",
        )

    if not isinstance(chave_secreta, str) or (
        len(chave_secreta.encode("utf-8")) < 32
    ):
        raise HTTPException(
            status_code=503,
            detail="Vinculacao temporariamente indisponivel.",
        )

    try:
        return vincular_agendamento_a_conta(
            db=db,
            token_sessao=credenciais.credentials,
            tenant_slug=dados.tenant_slug,
            codigo_publico=dados.codigo_publico,
            credencial_individual=dados.credencial_individual,
            chave_secreta=chave_secreta,
        )

    except SessaoVinculoInvalida:
        raise HTTPException(
            status_code=401,
            detail="Sessao invalida. Faca login novamente.",
        ) from None

    except VinculoNaoAutorizado:
        raise HTTPException(
            status_code=403,
            detail="Vinculacao nao autorizada.",
        ) from None


from fastapi import Query

from services.listagem_agendamentos_cliente_final_service import (
    listar_agendamentos_cliente_final,
)
from services.vinculo_conta_agendamento_service import (
    SessaoVinculoInvalida,
)


@router.get("/agendamentos")
def listar_agendamentos_cliente_final_http(
    tenant_slug: str | None = Query(
        default=None,
        min_length=1,
        max_length=160,
    ),
    limite: int = Query(default=20, ge=1, le=100),
    deslocamento: int = Query(default=0, ge=0, le=10000),
    credenciais: HTTPAuthorizationCredentials | None = Depends(
        bearer_cliente
    ),
    db: Session = Depends(get_db_cliente_final),
):
    if credenciais is None or not credenciais.credentials:
        raise HTTPException(
            status_code=401,
            detail="Autenticacao necessaria.",
        )

    try:
        reservas = listar_agendamentos_cliente_final(
            db=db,
            token_sessao=credenciais.credentials,
            tenant_slug=tenant_slug,
            limite=limite,
            deslocamento=deslocamento,
        )

    except SessaoVinculoInvalida:
        raise HTTPException(
            status_code=401,
            detail="Sessao invalida. Faca login novamente.",
        ) from None

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Estabelecimento invalido.",
        ) from None

    return {
        "agendamentos": reservas,
        "total": len(reservas),
    }


from services.detalhe_agendamento_cliente_final_service import (
    AgendamentoClienteNaoEncontrado,
    obter_detalhe_agendamento_cliente_final,
)


@router.get("/agendamentos/{agendamento_id}")
def obter_detalhe_agendamento_cliente_final_http(
    agendamento_id: int,
    tenant_slug: str = Query(min_length=1, max_length=160),
    credenciais: HTTPAuthorizationCredentials | None = Depends(
        bearer_cliente
    ),
    db: Session = Depends(get_db_cliente_final),
):
    if credenciais is None or not credenciais.credentials:
        raise HTTPException(
            status_code=401,
            detail="Autenticacao necessaria.",
        )

    if agendamento_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Identificador invalido.",
        )

    try:
        return obter_detalhe_agendamento_cliente_final(
            db=db,
            token_sessao=credenciais.credentials,
            tenant_slug=tenant_slug,
            agendamento_id=agendamento_id,
        )

    except SessaoVinculoInvalida:
        raise HTTPException(
            status_code=401,
            detail="Sessao invalida. Faca login novamente.",
        ) from None

    except AgendamentoClienteNaoEncontrado:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        ) from None

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Parametros invalidos.",
        ) from None


from services.cancelamento_conta_cliente_final_service import (
    CancelamentoClienteNaoEncontrado,
    CancelamentoClienteNaoPermitido,
    cancelar_agendamento_conta_cliente_final,
)


class CancelamentoContaClienteFinalEntrada(BaseModel):
    motivo_cancelamento: str | None = Field(
        default=None,
        max_length=500,
    )


@router.put("/agendamentos/{agendamento_id}/cancelar")
def cancelar_agendamento_conta_cliente_final_http(
    agendamento_id: int,
    dados: CancelamentoContaClienteFinalEntrada,
    tenant_slug: str = Query(min_length=1, max_length=160),
    credenciais: HTTPAuthorizationCredentials | None = Depends(
        bearer_cliente
    ),
    db: Session = Depends(get_db_cliente_final),
):
    if credenciais is None or not credenciais.credentials:
        raise HTTPException(
            status_code=401,
            detail="Autenticacao necessaria.",
        )

    if agendamento_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Identificador invalido.",
        )

    try:
        return cancelar_agendamento_conta_cliente_final(
            db=db,
            token_sessao=credenciais.credentials,
            tenant_slug=tenant_slug,
            agendamento_id=agendamento_id,
            motivo_cancelamento=dados.motivo_cancelamento,
        )

    except SessaoVinculoInvalida:
        raise HTTPException(
            status_code=401,
            detail="Sessao invalida. Faca login novamente.",
        ) from None

    except CancelamentoClienteNaoEncontrado:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        ) from None

    except CancelamentoClienteNaoPermitido as erro:
        raise HTTPException(
            status_code=403,
            detail=str(erro),
        ) from None

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Parametros invalidos.",
        ) from None


from services.reagendamento_conta_cliente_final_service import (
    ReagendamentoClienteNaoEncontrado,
    ReagendamentoClienteNaoPermitido,
    reagendar_agendamento_conta_cliente_final,
)


class ReagendamentoContaClienteFinalEntrada(BaseModel):
    data: str = Field(min_length=1, max_length=10)
    horario: str = Field(min_length=1, max_length=5)


@router.put("/agendamentos/{agendamento_id}/reagendar")
def reagendar_agendamento_conta_cliente_final_http(
    agendamento_id: int,
    dados: ReagendamentoContaClienteFinalEntrada,
    tenant_slug: str = Query(min_length=1, max_length=160),
    credenciais: HTTPAuthorizationCredentials | None = Depends(
        bearer_cliente
    ),
    db: Session = Depends(get_db_cliente_final),
):
    if credenciais is None or not credenciais.credentials:
        raise HTTPException(
            status_code=401,
            detail="Autenticacao necessaria.",
        )

    if agendamento_id <= 0:
        raise HTTPException(
            status_code=422,
            detail="Identificador invalido.",
        )

    try:
        return reagendar_agendamento_conta_cliente_final(
            db=db,
            token_sessao=credenciais.credentials,
            tenant_slug=tenant_slug,
            agendamento_id=agendamento_id,
            nova_data=dados.data,
            novo_horario=dados.horario,
        )

    except SessaoVinculoInvalida:
        raise HTTPException(
            status_code=401,
            detail="Sessao invalida. Faca login novamente.",
        ) from None

    except ReagendamentoClienteNaoEncontrado:
        raise HTTPException(
            status_code=404,
            detail="Agendamento nao encontrado.",
        ) from None

    except ReagendamentoClienteNaoPermitido as erro:
        raise HTTPException(
            status_code=403,
            detail=str(erro),
        ) from None

    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Parametros invalidos.",
        ) from None


# Vinculo conta-estabelecimento independente do OTP.
from services.login_cliente_final_service import (
    CredenciaisClienteInvalidas,
)
from services.vinculo_conta_estabelecimento_service import (
    VinculoEstabelecimentoNaoAutorizado,
    criar_vinculo_pendente_por_agendamento,
)


class VinculacaoEstabelecimentoClienteEntrada(BaseModel):
    tenant_slug: str
    agendamento_id: int


@router.post("/vincular-estabelecimento")
def vincular_estabelecimento_cliente_final_http(
    dados: VinculacaoEstabelecimentoClienteEntrada,
    credenciais: HTTPAuthorizationCredentials | None = Depends(
        bearer_cliente
    ),
    db: Session = Depends(get_db_cliente_final),
):
    """Cria vinculo pendente somente para reserva comprovada."""

    if credenciais is None or not credenciais.credentials:
        raise HTTPException(
            status_code=401,
            detail="Autenticacao necessaria.",
        )

    try:
        return criar_vinculo_pendente_por_agendamento(
            db=db,
            token_sessao=credenciais.credentials,
            tenant_slug=dados.tenant_slug,
            agendamento_id=dados.agendamento_id,
        )

    except CredenciaisClienteInvalidas:
        raise HTTPException(
            status_code=401,
            detail="Sessao invalida. Faca login novamente.",
        ) from None

    except VinculoEstabelecimentoNaoAutorizado:
        raise HTTPException(
            status_code=403,
            detail="Vinculacao nao autorizada.",
        ) from None
