from datetime import datetime, UTC
from typing import Any
import re

import stripe
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import models
from services.ciclo_vida_assinatura_service import (
    capturar_estado_assinatura,
    registrar_evento_ciclo_vida_assinatura,
)
from database import SessaoLocal
from security import (
    obter_contexto_usuario_logado,
    obter_saas_admin_logado,
    validar_tenant_logado,
)
from services.planos_service import (
    listar_planos_assinatura,
    obter_plano_assinatura,
)
from settings import settings


router = APIRouter(
    tags=["Assinaturas Stripe"],
)


class CriarCheckoutAssinatura(BaseModel):
    barbearia_id: int
    plano_codigo: str
    periodicidade: str | None = None


def get_db():
    db = SessaoLocal()

    try:
        yield db

    finally:
        db.close()


def configurar_stripe():
    if not settings.stripe_secret_key:
        raise HTTPException(
            status_code=500,
            detail="STRIPE_SECRET_KEY nÃ£o configurada.",
        )

    stripe.api_key = settings.stripe_secret_key


def obter_price_id_por_plano(
    plano_codigo: str,
    periodicidade: str | None = None,
) -> str:
    plano = obter_plano_assinatura(
        plano_codigo,
        periodicidade,
    )

    price_id = getattr(
        settings,
        plano.stripe_price_env,
        None,
    )

    if not price_id:
        raise HTTPException(
            status_code=500,
            detail=f"Price ID do plano {plano.codigo} nÃ£o configurado no .env.",
        )

    price_id = str(price_id).strip()

    if not re.match(r"^price_[A-Za-z0-9_]+$", price_id):
        raise HTTPException(
            status_code=500,
            detail=(
                f"Price ID invÃ¡lido para o plano {plano.codigo}. "
                "Use o ID real do Stripe que comeÃ§a com 'price_', "
                "nÃ£o o valor em reais."
            ),
        )

    return price_id


def timestamp_para_datetime(
    valor: Any,
) -> datetime | None:
    if not valor:
        return None

    try:
        return datetime.fromtimestamp(
            int(valor), UTC
        ).replace(tzinfo=None)

    except Exception:
        return None


def serializar_plano_empresa(
    barbearia: models.Barbearia,
) -> dict:
    return {
        "id": barbearia.id,
        "nome": barbearia.nome,
        "slug": barbearia.slug,
        "gateway_pagamento": barbearia.gateway_pagamento,
        "plano_codigo": barbearia.plano_codigo,
        "plano_periodicidade": barbearia.plano_periodicidade,
        "status_assinatura": barbearia.status_assinatura,
        "stripe_customer_id": barbearia.stripe_customer_id,
        "stripe_subscription_id": barbearia.stripe_subscription_id,
        "stripe_checkout_session_id": barbearia.stripe_checkout_session_id,
        "assinatura_iniciada_em": (
            barbearia.assinatura_iniciada_em.isoformat()
            if barbearia.assinatura_iniciada_em
            else None
        ),
        "assinatura_renova_em": (
            barbearia.assinatura_renova_em.isoformat()
            if barbearia.assinatura_renova_em
            else None
        ),
        "periodo_trial_ate": (
            barbearia.periodo_trial_ate.isoformat()
            if barbearia.periodo_trial_ate
            else None
        ),
        "ultima_cobranca_status": barbearia.ultima_cobranca_status,
        "status_pagamento": barbearia.status_pagamento,
        "vencimento_plano": (
            barbearia.vencimento_plano.isoformat()
            if barbearia.vencimento_plano
            else None
        ),
        "acesso_ativo": getattr(
            barbearia,
            "plano_ativo",
            None,
        ),
    }

def erro_stripe_customer_invalido(erro) -> bool:
    mensagem = ""

    try:
        mensagem = str(
            getattr(erro, "user_message", "")
            or getattr(erro, "message", "")
            or erro
        )
    except Exception:
        mensagem = str(erro)

    return "No such customer" in mensagem


def limpar_customer_stripe_invalido(db: Session, barbearia):
    barbearia.stripe_customer_id = None
    barbearia.stripe_subscription_id = None

    db.commit()
    db.refresh(barbearia)


@router.get("/api/saas/assinaturas/planos")
def listar_planos_saas(
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    return listar_planos_assinatura()

def obter_assinatura_stripe_validada(
    *,
    subscription_id,
    barbearia_id,
    customer_id,
):
    # Esta funcao consulta e valida identidade.
    # Nao concede acesso, nao registra pagamento
    # e nao modifica o banco de dados.
    assinatura_esperada = str(
        subscription_id or ""
    ).strip()

    empresa_esperada = str(
        barbearia_id or ""
    ).strip()

    cliente_esperado = str(
        customer_id or ""
    ).strip()

    if not all((
        assinatura_esperada,
        empresa_esperada,
        cliente_esperado,
    )):
        raise ValueError(
            "Identificadores obrigatorios da consulta Stripe ausentes."
        )

    configurar_stripe()

    assinatura = stripe.Subscription.retrieve(
        assinatura_esperada
    )

    # StripeObject permite conversao para dicionario.
    # Listas, strings e respostas nulas nao representam
    # uma assinatura valida.
    if not isinstance(assinatura, dict):
        if (
            assinatura is None
            or isinstance(
                assinatura,
                (list, tuple, str, bytes),
            )
        ):
            raise ValueError("Resposta Stripe invalida.")

        try:
            assinatura = dict(assinatura)
        except (TypeError, ValueError):
            raise ValueError(
                "Resposta Stripe invalida."
            ) from None

    if not assinatura:
        raise ValueError("Resposta Stripe invalida.")

    assinatura_recebida = str(
        assinatura.get("id") or ""
    ).strip()

    metadata = assinatura.get("metadata") or {}

    if not isinstance(metadata, dict):
        metadata = dict(metadata)

    empresa_recebida = str(
        metadata.get("barbearia_id") or ""
    ).strip()

    cliente_recebido = str(
        assinatura.get("customer") or ""
    ).strip()

    if assinatura_recebida != assinatura_esperada:
        raise ValueError(
            "Assinatura Stripe diferente da solicitada."
        )

    if empresa_recebida != empresa_esperada:
        raise ValueError(
            "Assinatura Stripe pertence a outra empresa."
        )

    if cliente_recebido != cliente_esperado:
        raise ValueError(
            "Assinatura Stripe pertence a outro cliente."
        )

    return assinatura


# BITSAGENDA_CHECKOUT_RECUPERACAO_REAL_V1
def decidir_recuperacao_checkout_stripe(
    *,
    sessao_esperada,
    sessao_recebida,
    status_sessao,
    assinatura_id=None,
):
    """
    Decide o proximo passo sem alterar dados ou liberar acesso.

    A verificacao real da sessao Stripe deve ocorrer antes
    de chamar esta funcao.
    """
    esperada = str(sessao_esperada or "").strip()
    recebida = str(sessao_recebida or "").strip()

    if not esperada or not recebida:
        return "bloquear"

    if esperada != recebida:
        return "bloquear"

    status = str(status_sessao or "").strip().lower()
    assinatura = str(assinatura_id or "").strip()

    if status == "open":
        return "reutilizar"

    if status == "complete":
        return "reconciliar"

    if status == "expired":
        if assinatura:
            return "reconciliar"
        return "verificar_expiracao"

    return "bloquear"


# BITSAGENDA_CHECKOUT_CONSULTA_VALIDADA_V1
# BITSAGENDA_CHECKOUT_EXPIRACAO_ELEGIBILIDADE_V1
def avaliar_expiracao_checkout_stripe(
    *,
    decisao,
    status_sessao,
    expires_at,
    assinatura_id,
    agora_unix,
):
    """
    Classificacao pura, sem chamadas externas.

    'candidata_verificacao_final' NAO autoriza novo checkout,
    nao limpa a sessao e nao confirma pagamento.
    """
    if decisao != "verificar_expiracao":
        return "bloquear"

    if str(status_sessao or "").strip().lower() != "expired":
        return "bloquear"

    if str(assinatura_id or "").strip():
        return "reconciliar"

    for valor in (expires_at, agora_unix):
        if (
            not isinstance(valor, int)
            or isinstance(valor, bool)
            or valor <= 0
        ):
            return "bloquear"

    if expires_at > agora_unix:
        return "bloquear"

    return "candidata_verificacao_final"


# BITSAGENDA_CHECKOUT_EXPIRACAO_VINCULO_LOCAL_V1
def verificar_vinculo_local_checkout_expirado(
    *,
    barbearia,
    consulta,
):
    """
    Segunda verificacao, sem efeitos colaterais.

    Recebe o resultado de uma consulta Stripe previamente
    validada. Nao cria, expira ou substitui sessoes.
    """
    if not isinstance(consulta, dict):
        return "bloquear"

    if consulta.get("elegibilidade_expiracao") != (
        "candidata_verificacao_final"
    ):
        return "bloquear"

    if consulta.get("decisao") != "verificar_expiracao":
        return "bloquear"

    if consulta.get("status") != "expired":
        return "bloquear"

    sessao_local = str(
        getattr(barbearia, "stripe_checkout_session_id", None) or ""
    ).strip()

    sessao_consultada = str(
        consulta.get("sessao_id") or ""
    ).strip()

    if (
        not sessao_local
        or not sessao_consultada
        or sessao_local != sessao_consultada
    ):
        return "bloquear"

    if str(consulta.get("subscription_id") or "").strip():
        return "reconciliar"

    if str(
        getattr(barbearia, "stripe_subscription_id", None) or ""
    ).strip():
        return "reconciliar"

    if getattr(barbearia, "plano_ativo", None) is not False:
        return "bloquear"

    estado = str(
        getattr(barbearia, "status_assinatura", None) or ""
    ).strip().lower()

    if estado != "checkout_criado":
        return "bloquear"

    return "verificacao_local_aprovada"


def consultar_checkout_stripe_validado(
    *,
    barbearia,
    sessao_id,
):
    """
    Consulta Stripe sem alterar o estado comercial.

    Esta funcao nao confirma pagamento, nao libera
    acesso e nao substitui o vinculo local.
    """
    esperada = str(
        getattr(barbearia, "stripe_checkout_session_id", None) or ""
    ).strip()

    recebida = str(sessao_id or "").strip()

    if not esperada or not recebida or esperada != recebida:
        raise HTTPException(
            status_code=409,
            detail="Sessao Stripe nao corresponde ao vinculo registrado.",
        )

    configurar_stripe()

    try:
        sessao = stripe.checkout.Session.retrieve(recebida)
    except stripe.error.StripeError as erro:
        raise HTTPException(
            status_code=502,
            detail="Nao foi possivel consultar a sessao Stripe.",
        ) from erro

    identificador = str(sessao.get("id") or "").strip()

    metadata = sessao.get("metadata") or {}

    empresa_recebida = str(
        metadata.get("barbearia_id") or ""
    ).strip()

    empresa_esperada = str(
        getattr(barbearia, "id", None) or ""
    ).strip()

    if (
        identificador != esperada
        or not empresa_esperada
        or empresa_recebida != empresa_esperada
        or sessao.get("mode") != "subscription"
    ):
        raise HTTPException(
            status_code=409,
            detail="Sessao Stripe nao pertence ao contrato esperado.",
        )

    decisao = decidir_recuperacao_checkout_stripe(
        sessao_esperada=esperada,
        sessao_recebida=identificador,
        status_sessao=sessao.get("status"),
        assinatura_id=sessao.get("subscription"),
    )

    if decisao == "bloquear":
        raise HTTPException(
            status_code=409,
            detail="Estado da sessao Stripe nao permite recuperacao.",
        )

    # BITSAGENDA_CHECKOUT_EXPIRES_AT_V1
    # O timestamp informa a expiracao declarada pelo Stripe.
    # Nao autoriza, por si so, criar outro checkout.
    expires_at_bruto = sessao.get("expires_at")
    expires_at = None

    if (
        isinstance(expires_at_bruto, int)
        and not isinstance(expires_at_bruto, bool)
        and expires_at_bruto > 0
    ):
        expires_at = expires_at_bruto

    # BITSAGENDA_CHECKOUT_EXPIRACAO_INTEGRADA_V1
    elegibilidade_expiracao = "nao_aplicavel"

    if decisao == "verificar_expiracao":
        elegibilidade_expiracao = avaliar_expiracao_checkout_stripe(
            decisao=decisao,
            status_sessao=sessao.get("status"),
            expires_at=expires_at,
            assinatura_id=sessao.get("subscription"),
            agora_unix=int(datetime.now(UTC).timestamp()),
        )

    return {
        "sessao_id": identificador,
        "status": sessao.get("status"),
        "decisao": decisao,
        "subscription_id": sessao.get("subscription"),
        "expires_at": expires_at,
        "elegibilidade_expiracao": elegibilidade_expiracao,
        "url": sessao.get("url") if decisao == "reutilizar" else None,
    }


# BITSAGENDA_STRIPE_CHAVE_VINCULADA_V1
def criar_sessao_checkout_stripe(*, barbearia, price_id: str, success_url: str, cancel_url: str, plano_codigo: str, periodicidade: str, tentativa_id=None, idempotency_key=None, payload_fingerprint_esperado=None, retornar_parametros=False):
    parametros_checkout = {'mode': 'subscription', 'line_items': [{'price': price_id, 'quantity': 1}], 'success_url': success_url, 'cancel_url': cancel_url, 'metadata': {'barbearia_id': str(barbearia.id), 'tenant_slug': str(barbearia.slug), 'plano_codigo': str(plano_codigo), 'periodicidade': str(periodicidade)}, 'subscription_data': {'metadata': {'barbearia_id': str(barbearia.id), 'tenant_slug': str(barbearia.slug), 'plano_codigo': str(plano_codigo), 'periodicidade': str(periodicidade)}}}
    if tentativa_id is not None:
        import re
        if not isinstance(tentativa_id, str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9_-]{0,63}', tentativa_id, flags=re.ASCII):
            raise ValueError('Tentativa de checkout invalida.')
        parametros_checkout['metadata']['tentativa_id'] = tentativa_id
        parametros_checkout['subscription_data']['metadata']['tentativa_id'] = tentativa_id
    if barbearia.stripe_customer_id:
        parametros_checkout['customer'] = barbearia.stripe_customer_id
    elif barbearia.email:
        parametros_checkout['customer_email'] = barbearia.email
    if idempotency_key is not None:
        import hashlib
        import hmac
        if tentativa_id is None or not isinstance(barbearia.id, int) or isinstance(barbearia.id, bool) or (barbearia.id <= 0):
            raise ValueError('Chave sem identidade valida de empresa e tentativa.')
        identificador = f'bitsagenda:stripe:checkout:create:v1:{barbearia.id}:{tentativa_id}'
        resumo = hashlib.sha256(identificador.encode('utf-8')).hexdigest()
        chave_esperada = f'bitsagenda-checkout-v1-{resumo}'
        if not isinstance(idempotency_key, str) or not hmac.compare_digest(idempotency_key, chave_esperada):
            raise ValueError('Chave nao corresponde a empresa e tentativa.')
    if idempotency_key is not None:
        import re
        if not isinstance(idempotency_key, str) or not re.fullmatch('bitsagenda-checkout-v1-[0-9a-f]{64}', idempotency_key, flags=re.ASCII):
            raise ValueError('Chave de idempotencia invalida.')
        parametros_checkout['idempotency_key'] = idempotency_key
    if payload_fingerprint_esperado is not None:
        import hashlib
        import hmac
        import json
        import re
        if not isinstance(payload_fingerprint_esperado, str) or not re.fullmatch('[0-9a-f]{64}', payload_fingerprint_esperado, flags=re.ASCII):
            raise ValueError('Fingerprint esperado invalido.')
        if tentativa_id is None or idempotency_key is None:
            raise ValueError('Fingerprint exige tentativa e chave de idempotencia.')
        parametros_comerciais = {chave: valor for chave, valor in parametros_checkout.items() if chave != 'idempotency_key'}
        try:
            canonico = json.dumps(parametros_comerciais, sort_keys=True, separators=(',', ':'), ensure_ascii=True, allow_nan=False)
        except (TypeError, ValueError, OverflowError) as erro:
            raise ValueError('Payload nao canonico.') from erro
        fingerprint_real = hashlib.sha256(canonico.encode('utf-8')).hexdigest()
        if not hmac.compare_digest(fingerprint_real, payload_fingerprint_esperado):
            raise ValueError('Payload Stripe diverge da reserva.')
    if retornar_parametros:
        from copy import deepcopy
        return deepcopy(parametros_checkout)
    return stripe.checkout.Session.create(**parametros_checkout)


def criar_checkout_stripe_para_barbearia(*, barbearia: models.Barbearia, plano_codigo: str, db: Session, origem: str='admin', periodicidade: str | None=None) -> dict:
    status_atual = str(getattr(barbearia, 'status_assinatura', None) or '').strip().lower()
    assinatura_atual = str(getattr(barbearia, 'stripe_subscription_id', None) or '').strip()
    estados_encerrados = {'canceled', 'cancelled', 'cancelado', 'cancelada', 'incomplete_expired'}
    assinatura_vigente = bool(assinatura_atual) and status_atual not in estados_encerrados
    plano_comercial_vigente = getattr(barbearia, 'plano_ativo', None) is True and status_atual in {'active', 'ativa', 'trialing'}
    if assinatura_vigente or plano_comercial_vigente:
        raise HTTPException(status_code=409, detail='Esta empresa ja possui uma assinatura vigente. Use o fluxo de alteracao ou regularizacao do contrato existente.')
    sessao_pendente = str(getattr(barbearia, 'stripe_checkout_session_id', None) or '').strip()
    if status_atual == 'checkout_criado' and sessao_pendente:
        consulta = consultar_checkout_stripe_validado(barbearia=barbearia, sessao_id=sessao_pendente)
        if consulta['decisao'] == 'reutilizar' and consulta.get('url'):
            return {'mensagem': 'Checkout pendente recuperado.', 'checkout_url': consulta['url'], 'checkout_session_id': consulta['sessao_id'], 'empresa': serializar_plano_empresa(barbearia)}
        if consulta['decisao'] == 'verificar_expiracao':
            verificacao = verificar_vinculo_local_checkout_expirado(barbearia=barbearia, consulta=consulta)
            if verificacao == 'verificacao_local_aprovada':
                raise HTTPException(status_code=409, detail='Sessao expirada validada localmente. A recuperacao transacional ainda e necessaria antes de uma nova contratacao.')
            if verificacao == 'reconciliar':
                raise HTTPException(status_code=409, detail='Existe uma assinatura que precisa ser reconciliada antes de outro checkout.')
        raise HTTPException(status_code=409, detail='O checkout existente precisa ser reconciliado ou ter sua expiracao verificada antes de uma nova contratacao.')
    configurar_stripe()
    plano = obter_plano_assinatura(plano_codigo, periodicidade)
    price_id = obter_price_id_por_plano(plano.codigo, plano.periodicidade)
    frontend_base_url = settings.frontend_base_url.rstrip('/')
    if origem == 'saas':
        success_url = f'{frontend_base_url}/saas.html?stripe=sucesso&empresa_id={barbearia.id}'
        cancel_url = f'{frontend_base_url}/saas.html?stripe=cancelado&empresa_id={barbearia.id}'
    else:
        success_url = f'{frontend_base_url}/admin.html?tenant={barbearia.slug}&stripe=sucesso&empresa_id={barbearia.id}'
        cancel_url = f'{frontend_base_url}/admin.html?tenant={barbearia.slug}&stripe=cancelado&empresa_id={barbearia.id}'
    if getattr(settings, 'stripe_checkout_reserva_ativa', False):
        from datetime import datetime, timedelta, timezone
        from uuid import uuid4
        from database import SessaoLocal
        from services.stripe_checkout_idempotencia import gerar_chave_idempotencia_checkout
        from services.stripe_checkout_payload_completo import gerar_fingerprint_payload_checkout
        from services.stripe_checkout_reserva_sql import executar_reserva_checkout_isolada
        from services.stripe_checkout_reserva_cas import executar_registro_sessao_reserva_isolado
        tentativa_id = uuid4().hex
        chave = gerar_chave_idempotencia_checkout(barbearia_id=barbearia.id, tentativa_id=tentativa_id)
        parametros = criar_sessao_checkout_stripe(barbearia=barbearia, price_id=price_id, success_url=success_url, cancel_url=cancel_url, plano_codigo=plano.codigo, periodicidade=plano.periodicidade, tentativa_id=tentativa_id, idempotency_key=chave, retornar_parametros=True)
        payload_comercial = {nome: valor for nome, valor in parametros.items() if nome != 'idempotency_key'}
        fingerprint = gerar_fingerprint_payload_checkout(parametros_checkout=payload_comercial)
        agora = datetime.now(timezone.utc)
        resultado_reserva = executar_reserva_checkout_isolada(abrir_sessao=SessaoLocal, db_comercial=db, tabela=models.ReservaCheckoutStripe.__table__, barbearia_id=barbearia.id, tentativa_id=tentativa_id, payload_fingerprint=fingerprint, agora_utc=agora, expira_em_utc=agora + timedelta(minutes=30))
        if resultado_reserva != 'reserva_conquistada':
            # BITSAGENDA_RESERVA_RECUPERACAO_INTEGRADA_V1
            from services.stripe_checkout_reserva_snapshot import (
                consultar_snapshot_reserva_checkout,
            )
            from services.stripe_checkout_reserva_orquestracao import (
                recuperar_checkout_reservado,
            )

            situacao_snapshot, snapshot = consultar_snapshot_reserva_checkout(
                abrir_sessao=SessaoLocal,
                db_comercial=db,
                tabela=models.ReservaCheckoutStripe.__table__,
                barbearia_id=barbearia.id,
            )

            if situacao_snapshot == 'reserva_encontrada':
                tentativa_persistida = snapshot.get('tentativa_id')
                if (
                    isinstance(tentativa_persistida, str)
                    and tentativa_persistida
                    and snapshot.get('estado') == 'sessao_criada'
                    and snapshot.get('stripe_checkout_session_id')
                ):
                    parametros_recuperacao = criar_sessao_checkout_stripe(
                        barbearia=barbearia,
                        price_id=price_id,
                        success_url=success_url,
                        cancel_url=cancel_url,
                        plano_codigo=plano.codigo,
                        periodicidade=plano.periodicidade,
                        tentativa_id=tentativa_persistida,
                        retornar_parametros=True,
                    )
                    payload_recuperacao = {
                        nome: valor
                        for nome, valor in parametros_recuperacao.items()
                        if nome != 'idempotency_key'
                    }
                    fingerprint_recuperacao = (
                        gerar_fingerprint_payload_checkout(
                            parametros_checkout=payload_recuperacao
                        )
                    )

                    sessao_id_consultada = None

                    def consultar_sessao_reservada(sessao_id):
                        nonlocal sessao_id_consultada
                        configurar_stripe()
                        resposta_remota = dict(
                            stripe.checkout.Session.retrieve(sessao_id)
                        )
                        sessao_id_consultada = sessao_id
                        return resposta_remota

                    decisao_recuperacao, url_recuperacao = (
                        recuperar_checkout_reservado(
                            abrir_sessao=SessaoLocal,
                            db_comercial=db,
                            tabela=models.ReservaCheckoutStripe.__table__,
                            barbearia=barbearia,
                            payload_fingerprint_esperado=fingerprint_recuperacao,
                            consultar_sessao_remota=consultar_sessao_reservada,
                        )
                    )

                    if (
                        decisao_recuperacao == 'recuperar_sessao_existente'
                        and url_recuperacao
                    ):
                        return {
                            'mensagem': 'Checkout reservado recuperado.',
                            'checkout_url': url_recuperacao,
                            'checkout_session_id': sessao_id_consultada,
                            'empresa': serializar_plano_empresa(barbearia),
                        }

            raise HTTPException(
                status_code=409,
                detail=(
                    'Checkout em processamento ou indisponivel. '
                    'A tentativa exige verificacao antes de repetir.'
                ),
            )
        try:
            checkout = criar_sessao_checkout_stripe(barbearia=barbearia, price_id=price_id, success_url=success_url, cancel_url=cancel_url, plano_codigo=plano.codigo, periodicidade=plano.periodicidade, tentativa_id=tentativa_id, idempotency_key=chave, payload_fingerprint_esperado=fingerprint)
        except Exception as erro:
            raise HTTPException(status_code=409, detail='Resultado da criacao do checkout nao confirmado. A tentativa precisa ser reconciliada.') from erro
        resultado_cas = executar_registro_sessao_reserva_isolado(abrir_sessao=SessaoLocal, db_comercial=db, tabela=models.ReservaCheckoutStripe.__table__, barbearia_id=barbearia.id, tentativa_id=tentativa_id, sessao_id=checkout.id, agora_utc=datetime.now(timezone.utc))
        if resultado_cas != 'sessao_registrada':
            raise HTTPException(status_code=409, detail='Sessao Stripe criada, mas registro local nao confirmado. Conciliacao necessaria antes de nova tentativa.')
    else:
        try:
            checkout = criar_sessao_checkout_stripe(barbearia=barbearia, price_id=price_id, success_url=success_url, cancel_url=cancel_url, plano_codigo=plano.codigo, periodicidade=plano.periodicidade)
        except stripe.error.InvalidRequestError as erro:
            if erro_stripe_customer_invalido(erro) and barbearia.stripe_customer_id:
                limpar_customer_stripe_invalido(db, barbearia)
                checkout = criar_sessao_checkout_stripe(barbearia=barbearia, price_id=price_id, success_url=success_url, cancel_url=cancel_url, plano_codigo=plano.codigo, periodicidade=plano.periodicidade)
            else:
                raise HTTPException(status_code=400, detail=f'Erro ao criar checkout no Stripe. Verifique se o Price ID existe no painel do Stripe ou se os dados da empresa estÃ£o corretos. Detalhe: {str(erro)}')
        except stripe.error.StripeError as erro:
            raise HTTPException(status_code=502, detail=f'Erro de comunicaÃ§Ã£o com o Stripe. Detalhe: {str(erro)}')
    barbearia.gateway_pagamento = 'stripe'
    acesso_comercial_vigente = getattr(barbearia, 'plano_ativo', None) is True and str(getattr(barbearia, 'status_assinatura', None) or '').strip().lower() in {'active', 'ativa', 'trialing'}
    if not acesso_comercial_vigente:
        barbearia.status_assinatura = 'checkout_criado'
        barbearia.status_pagamento = 'pendente'
        barbearia.plano_ativo = False
    barbearia.stripe_checkout_session_id = checkout['id']
    db.commit()
    db.refresh(barbearia)
    return {'mensagem': 'Checkout criado com sucesso.', 'checkout_url': checkout['url'], 'checkout_session_id': checkout['id'], 'empresa': serializar_plano_empresa(barbearia)}


@router.post("/api/saas/assinaturas/checkout")
def criar_checkout_assinatura_saas(
    dados: CriarCheckoutAssinatura,
    db: Session = Depends(get_db),
    _usuario_admin: str = Depends(
        obter_saas_admin_logado
    ),
):
    configurar_stripe()

    barbearia = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.id == dados.barbearia_id
        )
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa nÃ£o encontrada.",
        )

    plano = obter_plano_assinatura(
        dados.plano_codigo
    )

    price_id = obter_price_id_por_plano(
        plano.codigo
    )

    frontend_base_url = settings.frontend_base_url.rstrip("/")

    success_url = (
        f"{frontend_base_url}/saas.html"
        f"?stripe=sucesso"
        f"&empresa_id={barbearia.id}"
    )

    cancel_url = (
        f"{frontend_base_url}/saas.html"
        f"?stripe=cancelado"
        f"&empresa_id={barbearia.id}"
    )

    return criar_checkout_stripe_para_barbearia(
        barbearia=barbearia,
        plano_codigo=dados.plano_codigo,
        db=db,
        periodicidade=dados.periodicidade,
        origem="saas",
    )


@router.post("/api/{tenant_slug}/admin/assinaturas/stripe/checkout")
def criar_checkout_assinatura_admin(
    tenant_slug: str,
    dados: CriarCheckoutAssinatura,
    db: Session = Depends(get_db),
    _tenant_logado: str = Depends(
        validar_tenant_logado
    ),
    contexto_usuario: dict = Depends(
        obter_contexto_usuario_logado
    ),
):
    # BITSAGENDA_CHECKOUT_GESTOR_V1
    if (
        str(contexto_usuario.get("papel") or "").strip().lower()
        != "gestor"
    ):
        raise HTTPException(
            status_code=403,
            detail="Apenas o gestor pode contratar assinaturas.",
        )

    if tenant_slug != _tenant_logado:
        raise HTTPException(
            status_code=403,
            detail="Tenant invÃ¡lido para esta sessÃ£o.",
        )

    barbearia = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.slug == tenant_slug
        )
        .first()
    )

    if not barbearia:
        raise HTTPException(
            status_code=404,
            detail="Empresa nÃ£o encontrada.",
        )

    status_assinatura = (
        barbearia.status_assinatura
        or ""
    ).strip().lower()

    if status_assinatura == "desativada":
        raise HTTPException(
            status_code=403,
            detail=(
                "Esta empresa foi desativada pela administraÃ§Ã£o da plataforma. "
                "Somente o Painel Mestre pode reativar o acesso."
            ),
        )

    # BITSAGENDA_CHECKOUT_DUPLICADO_V1
    assinatura_stripe_id = str(
        barbearia.stripe_subscription_id or ""
    ).strip()

    estados_encerrados = {
        "canceled",
        "cancelled",
        "cancelado",
        "cancelada",
        "incomplete_expired",
    }

    if (
        assinatura_stripe_id
        and status_assinatura not in estados_encerrados
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Esta empresa ja possui uma assinatura Stripe "
                "vinculada. Utilize o fluxo de alteracao ou "
                "regularizacao da assinatura existente."
            ),
        )

    return criar_checkout_stripe_para_barbearia(
        barbearia=barbearia,
        plano_codigo=dados.plano_codigo,
        db=db,
        periodicidade=dados.periodicidade,
    )


def bloquear_barbearia_stripe(db, barbearia_id):
    """
    Consulta uma empresa com bloqueio transacional.

    O chamador controla commit e rollback.
    No PostgreSQL, FOR UPDATE bloqueia a linha
    ate o encerramento da transacao.

    Esta funcao nao concede acesso nem altera
    dados financeiros.
    """
    if (
        isinstance(barbearia_id, bool)
        or barbearia_id is None
    ):
        raise ValueError(
            "Identificador da empresa Stripe invalido."
        )

    identificador_texto = str(barbearia_id).strip()

    if (
        not identificador_texto.isdecimal()
        or int(identificador_texto) <= 0
    ):
        raise ValueError(
            "Identificador da empresa Stripe invalido."
        )

    identificador = int(identificador_texto)

    return (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.id == identificador
        )
        .with_for_update()
        .first()
    )


def atualizar_barbearia_por_assinatura(
    db: Session,
    subscription: dict,
    tipo_evento_stripe: str | None = None,
    commit: bool = True,
):
    metadata = subscription.get("metadata") or {}

    barbearia_id = metadata.get("barbearia_id")
    plano_codigo = metadata.get("plano_codigo")

    if not barbearia_id:
        return

    barbearia = bloquear_barbearia_stripe(db, barbearia_id)

    if not barbearia:
        return

    status_assinatura_atual = (
        barbearia.status_assinatura
        or ""
    ).strip().lower()

    if status_assinatura_atual == "desativada":
        return

    assinatura_vigente = str(
        barbearia.stripe_subscription_id or ""
    ).strip()

    assinatura_recebida = str(
        subscription.get("id") or ""
    ).strip()

    # Sem um ID valido, nao e seguro substituir o vinculo.
    if not assinatura_recebida:
        return

    # Eventos de outro contrato nao podem atualizar
    # a assinatura atualmente vinculada a empresa.
    if (
        assinatura_vigente
        and assinatura_vigente != assinatura_recebida
    ):
        # Uma nova assinatura pode chegar antes do
        # checkout que autoriza seu vinculo.
        sessao_pendente = str(
            getattr(
                barbearia,
                "stripe_checkout_session_id",
                None,
            ) or ""
        ).strip()

        if (
            status_assinatura_atual == "checkout_criado"
            and sessao_pendente
        ):
            return "adiado"

        return

    estado_anterior_assinatura = (
        capturar_estado_assinatura(
            barbearia
        )
    )

    plano = None

    if plano_codigo:
        try:
            plano = obter_plano_assinatura(
                plano_codigo
            )

        except ValueError:
            plano = None

    status_stripe = subscription.get("status")

    barbearia.gateway_pagamento = "stripe"
    barbearia.stripe_subscription_id = subscription.get("id")
    barbearia.status_assinatura = status_stripe or "desconhecido"

    if plano:
        barbearia.plano_codigo = plano.codigo
        barbearia.plano_periodicidade = plano.periodicidade
        barbearia.valor_mensal = plano.valor_mensal_equivalente

    current_period_start = subscription.get("current_period_start")
    current_period_end = subscription.get("current_period_end")
    trial_end = subscription.get("trial_end")

    assinatura_iniciada_em_convertido = timestamp_para_datetime(
        current_period_start
    )

    if assinatura_iniciada_em_convertido is not None:
        barbearia.assinatura_iniciada_em = assinatura_iniciada_em_convertido

    assinatura_renova_em_convertido = timestamp_para_datetime(
        current_period_end
    )

    if assinatura_renova_em_convertido is not None:
        barbearia.assinatura_renova_em = assinatura_renova_em_convertido

    periodo_trial_ate_convertido = timestamp_para_datetime(
        trial_end
    )

    if periodo_trial_ate_convertido is not None:
        barbearia.periodo_trial_ate = periodo_trial_ate_convertido

    if status_stripe == "active":
        barbearia.status_pagamento = "em_dia"
        barbearia.plano_ativo = True
        barbearia.ultimo_pagamento_em = datetime.now(UTC).replace(tzinfo=None)

        if barbearia.assinatura_renova_em:
            barbearia.vencimento_plano = (
                barbearia.assinatura_renova_em.date()
            )

    elif status_stripe == "trialing":
        cobranca_confirmada = (
            (barbearia.ultima_cobranca_status or "").strip().lower()
            == "paid"
            and (barbearia.status_pagamento or "").strip().lower()
            == "em_dia"
        )

        if not cobranca_confirmada:
            barbearia.status_pagamento = "trial"

        barbearia.plano_ativo = True

        if barbearia.assinatura_renova_em:
            barbearia.vencimento_plano = (
                barbearia.assinatura_renova_em.date()
            )

    elif status_stripe in {
        "past_due",
        "unpaid",
    }:
        barbearia.status_pagamento = "pendente"

    elif status_stripe in {
        "canceled",
        "incomplete_expired",
    }:
        barbearia.status_pagamento = "cancelado"
        barbearia.plano_ativo = False

    registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento=(
            tipo_evento_stripe
            or "stripe_subscription_updated"
        ),
        origem="stripe_subscription",
        estado_anterior=estado_anterior_assinatura,
        referencia_externa=subscription.get("id"),
        detalhes={
            "status_stripe": status_stripe,
        },
    )

    if commit:
        db.commit()


def atualizar_barbearia_por_invoice(
    db: Session,
    invoice: dict,
    tipo_evento_stripe: str | None = None,
    commit: bool = True,
):
    subscription_id = invoice.get("subscription")

    if not subscription_id:
        return

    barbearia = (
        db.query(models.Barbearia)
        .filter(
            models.Barbearia.stripe_subscription_id == subscription_id
        )
        .first()
    )

    if not barbearia:
        return
    # A busca inicial identifica a empresa pela assinatura Stripe.
    # O bloqueio usa a chave interna da empresa encontrada.
    barbearia = bloquear_barbearia_stripe(db, barbearia.id)

    # A assinatura pode ter mudado enquanto a transacao
    # aguardava o bloqueio da linha da empresa.
    if not barbearia or barbearia.stripe_subscription_id != subscription_id:
        return


    status_assinatura_atual = (
        barbearia.status_assinatura
        or ""
    ).strip().lower()

    if status_assinatura_atual == "desativada":
        return

    estado_anterior_assinatura = (
        capturar_estado_assinatura(
            barbearia
        )
    )

    status_invoice = invoice.get("status")

    barbearia.ultima_cobranca_status = status_invoice

    if status_invoice == "paid":
        barbearia.status_pagamento = "em_dia"
        barbearia.plano_ativo = True
        barbearia.ultimo_pagamento_em = datetime.now(UTC).replace(tzinfo=None)

    elif status_invoice in {
        "open",
        "uncollectible",
        "void",
    }:
        barbearia.status_pagamento = "pendente"

    registrar_evento_ciclo_vida_assinatura(
        db,
        barbearia=barbearia,
        tipo_evento=(
            tipo_evento_stripe
            or "stripe_invoice_updated"
        ),
        origem="stripe_invoice",
        estado_anterior=estado_anterior_assinatura,
        referencia_externa=(
            invoice.get("id")
            or subscription_id
        ),
        detalhes={
            "status_invoice": status_invoice,
            "subscription_id": subscription_id,
        },
    )

    if commit:
        db.commit()


@router.post("/api/webhooks/stripe")
async def webhook_stripe(
    request: Request,
    stripe_signature: str | None = Header(
        default=None,
        alias="Stripe-Signature",
    ),
    db: Session = Depends(get_db),
):
    if not settings.stripe_webhook_secret:
        raise HTTPException(
            status_code=500,
            detail="STRIPE_WEBHOOK_SECRET nÃ£o configurada.",
        )

    payload = await request.body()

    try:
        evento = stripe.Webhook.construct_event(
            payload=payload,
            sig_header=stripe_signature,
            secret=settings.stripe_webhook_secret,
        )

    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Payload invÃ¡lido.",
        )

    except stripe.error.SignatureVerificationError:
        raise HTTPException(
            status_code=400,
            detail="Assinatura do webhook invÃ¡lida.",
        )

    tipo_evento = evento["type"]
    objeto = evento["data"]["object"]

    stripe_event_id = str(
        evento.get("id") or ""
    ).strip()

    if not stripe_event_id or len(stripe_event_id) > 200:
        raise HTTPException(
            status_code=400,
            detail="ID do evento Stripe ausente ou invalido.",
        )

    criado_stripe_em = None
    timestamp_evento = evento.get("created")

    if timestamp_evento is not None:
        try:
            criado_stripe_em = datetime.fromtimestamp(
                int(timestamp_evento),
                UTC,
            ).replace(tzinfo=None)
        except (TypeError, ValueError, OverflowError):
            raise HTTPException(
                status_code=400,
                detail="Data do evento Stripe invalida.",
            )

    registro = models.EventoStripeRecebido(
        stripe_event_id=stripe_event_id,
        tipo_evento=tipo_evento,
        status="processando",
        criado_stripe_em=criado_stripe_em,
    )

    # A reserva e a alteracao financeira participam
    # da mesma transacao. Nenhum commit antecipado.
    try:
        db.add(registro)
        db.flush()
    except IntegrityError:
        db.rollback()

        anterior = (
            db.query(models.EventoStripeRecebido)
            .filter(
                models.EventoStripeRecebido.stripe_event_id
                == stripe_event_id
            )
            .first()
        )

        if anterior and anterior.status in {
            "processado",
            "ignorado",
        }:
            return {
                "recebido": True,
                "duplicado": True,
            }

        # Evento recebido antes da autorizacao comercial.
        # Nunca reaplicar o snapshot antigo nem efeitos
        # financeiros durante sua finalizacao.
        if anterior and anterior.status == "adiado":
            tipos_assinatura = {
                "customer.subscription.created",
                "customer.subscription.updated",
                "customer.subscription.deleted",
            }

            if (
                tipo_evento in tipos_assinatura
                and anterior.tipo_evento == tipo_evento
            ):
                metadata_adiada = objeto.get("metadata") or {}

                empresa_id_adiada = str(
                    metadata_adiada.get("barbearia_id") or ""
                ).strip()

                assinatura_adiada = str(
                    objeto.get("id") or ""
                ).strip()

                cliente_evento_adiado = str(
                    objeto.get("customer") or ""
                ).strip()

                if (
                    empresa_id_adiada.isdecimal()
                    and assinatura_adiada
                    and cliente_evento_adiado
                ):
                    # A leitura anterior da idempotencia iniciou
                    # uma transacao. Encerra-la antes da chamada
                    # externa, sem alterar dados financeiros.
                    db.rollback()

                    # Valida somente a identidade da assinatura.
                    # A resposta nao autoriza a finalizacao.
                    obter_assinatura_stripe_validada(
                        subscription_id=assinatura_adiada,
                        barbearia_id=int(empresa_id_adiada),
                        customer_id=cliente_evento_adiado,
                    )

                    # A empresa pode ter mudado enquanto a Stripe
                    # respondia. Consultar o estado novamente.
                    empresa_adiada = bloquear_barbearia_stripe(
                        db, empresa_id_adiada
                    )

                    # Outra reentrega pode ter finalizado o evento
                    # durante a chamada externa. Reler o registro
                    # dentro da nova transacao.
                    anterior = (
                        db.query(models.EventoStripeRecebido)
                        .filter(
                            models.EventoStripeRecebido.stripe_event_id
                            == stripe_event_id
                        )
                        .with_for_update()
                        .populate_existing()
                        .first()
                    )

                    # Outra entrega ja pode ter concluido o evento.
                    # Confirmar o mesmo tipo antes de responder sucesso.
                    if (
                        anterior is not None
                        and anterior.status == "processado"
                        and anterior.tipo_evento == tipo_evento
                    ):
                        db.rollback()
                        return {
                            "recebido": True,
                            "duplicado": True,
                        }

                    if (
                        anterior is None
                        or anterior.status != "adiado"
                        or anterior.tipo_evento != tipo_evento
                    ):
                        raise HTTPException(
                            status_code=503,
                            detail="Evento Stripe ainda nao concluido.",
                        )

                    if empresa_adiada is not None:
                        assinatura_atual = str(
                            empresa_adiada.stripe_subscription_id
                            or ""
                        ).strip()

                        cliente_atual = str(
                            empresa_adiada.stripe_customer_id
                            or ""
                        ).strip()

                        sessao_autorizada = str(
                            getattr(
                                empresa_adiada,
                                "stripe_checkout_session_id",
                                None,
                            ) or ""
                        ).strip()

                        estado_atual = str(
                            empresa_adiada.status_assinatura
                            or ""
                        ).strip().lower()

                        if (
                            assinatura_atual == assinatura_adiada
                            and cliente_atual
                            and cliente_evento_adiado
                            and cliente_evento_adiado == cliente_atual
                            and sessao_autorizada
                            and estado_atual not in {
                                "checkout_criado",
                                "desativada",
                            }
                        ):
                            # A identidade externa ja foi validada.
                            # Esta decisao utiliza exclusivamente
                            # os vinculos comerciais relidos apos
                            # o bloqueio da empresa.
                            anterior.status = "processado"
                            anterior.processado_em = (
                                datetime.now(UTC).replace(
                                    tzinfo=None
                                )
                            )
                            db.commit()

                            return {
                                "recebido": True,
                                "recuperado": True,
                            }

        raise HTTPException(
            status_code=503,
            detail="Evento Stripe ainda nao concluido.",
        )

    try:
        if tipo_evento in {
            "customer.subscription.created",
            "customer.subscription.updated",
            "customer.subscription.deleted",
        }:
            resultado_assinatura = atualizar_barbearia_por_assinatura(
                db,
                objeto,
                tipo_evento_stripe=tipo_evento,
                commit=False,
            )

            if resultado_assinatura == "adiado":
                registro.status = "adiado"
                db.commit()

                return {
                    "recebido": True,
                    "adiado": True,
                }

        if tipo_evento in {
            "invoice.paid",
            "invoice.payment_failed",
            "invoice.payment_succeeded",
        }:
            atualizar_barbearia_por_invoice(
                db,
                objeto,
                tipo_evento_stripe=tipo_evento,
                commit=False,
            )

        if tipo_evento == "checkout.session.completed":
            barbearia_id = (
                objeto.get("metadata", {})
                .get("barbearia_id")
            )

            subscription_id = objeto.get("subscription")
            customer_id = objeto.get("customer")

            if barbearia_id:
                barbearia = bloquear_barbearia_stripe(db, barbearia_id)

                if barbearia:
                    status_assinatura_atual = (
                        barbearia.status_assinatura
                        or ""
                    ).strip().lower()

                    if status_assinatura_atual == "desativada":
                        registro.status = "ignorado"
                        registro.processado_em = datetime.now(
                            UTC
                        ).replace(tzinfo=None)
                        db.commit()

                        return {
                            "received": True,
                            "ignored": True,
                            "reason": (
                                "Empresa desativada manualmente "
                                "pelo SaaS Master."
                            ),
                        }

                    sessao_esperada = str(
                        getattr(
                            barbearia,
                            "stripe_checkout_session_id",
                            None,
                        ) or ""
                    ).strip()

                    sessao_recebida = str(
                        objeto.get("id") or ""
                    ).strip()

                    if (
                        sessao_esperada
                        and sessao_recebida != sessao_esperada
                    ):
                        registro.status = "ignorado"
                        registro.processado_em = datetime.now(
                            UTC
                        ).replace(tzinfo=None)
                        db.commit()

                        return {
                            "received": True,
                            "ignored": True,
                            "reason": (
                                "Sessao Stripe diferente da "
                                "contratacao registrada."
                            ),
                        }

                    # Um checkout antigo da mesma assinatura
                    # nao pode rebaixar um estado ja ativo
                    # nem reverter um cancelamento efetivado.
                    assinatura_existente = str(
                        barbearia.stripe_subscription_id or ""
                    ).strip()

                    assinatura_checkout = str(
                        subscription_id or ""
                    ).strip()

                    checkout_mesma_assinatura = (
                        bool(assinatura_existente)
                        and bool(assinatura_checkout)
                        and assinatura_existente == assinatura_checkout
                    )

                    estados_preservados = {
                        "active",
                        "ativa",
                        "canceled",
                        "cancelada",
                    }

                    if (
                        checkout_mesma_assinatura
                        and status_assinatura_atual
                        in estados_preservados
                    ):
                        registro.status = "ignorado"
                        registro.processado_em = datetime.now(
                            UTC
                        ).replace(tzinfo=None)
                        db.commit()

                        return {
                            "received": True,
                            "ignored": True,
                            "reason": (
                                "Checkout antigo da mesma assinatura "
                                "nao substitui estado comercial vigente."
                            ),
                        }

                    estado_anterior_checkout = (
                        capturar_estado_assinatura(
                            barbearia
                        )
                    )

                    payment_status = (
                        objeto.get("payment_status")
                        or ""
                    ).strip().lower()

                    # Somente uma sessao registrada e correspondente
                    # autoriza consulta para reconciliacao.
                    assinatura_consultada = None

                    if sessao_esperada:
                        if not subscription_id or not customer_id:
                            raise ValueError(
                                "Checkout Stripe sem identificadores "
                                "para reconciliacao."
                            )

                        assinatura_consultada = (
                            obter_assinatura_stripe_validada(
                                subscription_id=subscription_id,
                                barbearia_id=barbearia.id,
                                customer_id=customer_id,
                            )
                        )

                    barbearia.stripe_subscription_id = subscription_id
                    barbearia.stripe_customer_id = customer_id

                    if assinatura_consultada is not None:
                        status_atual_stripe = str(
                            assinatura_consultada.get("status") or ""
                        ).strip().lower()

                        if status_atual_stripe == "canceled":
                            barbearia.status_assinatura = "canceled"
                            barbearia.status_pagamento = "cancelado"
                            barbearia.plano_ativo = False

                        elif status_atual_stripe == "active":
                            barbearia.status_assinatura = "ativa"
                            if payment_status == "paid":
                                barbearia.status_pagamento = "em_dia"
                                barbearia.plano_ativo = True
                            else:
                                barbearia.status_pagamento = "pendente"
                                barbearia.plano_ativo = False

                        else:
                            # Trial, cobranca pendente e estados
                            # desconhecidos nao confirmam pagamento.
                            barbearia.status_assinatura = (
                                status_atual_stripe or "desconhecido"
                            )
                            barbearia.status_pagamento = "pendente"
                            barbearia.plano_ativo = False

                        renovacao_stripe = (
                            assinatura_consultada.get(
                                "current_period_end"
                            )
                        )

                        if renovacao_stripe is not None:
                            barbearia.assinatura_renova_em = (
                                datetime.fromtimestamp(
                                    int(renovacao_stripe), UTC
                                ).replace(tzinfo=None)
                            )

                    elif payment_status == "paid":
                        # Compatibilidade temporaria com checkout
                        # legado sem sessao registrada.
                        barbearia.status_pagamento = "em_dia"
                        barbearia.status_assinatura = "ativa"
                        barbearia.plano_ativo = True
                    else:
                        barbearia.status_pagamento = "pendente"
                        barbearia.status_assinatura = "checkout_concluido"
                        barbearia.plano_ativo = False

                    registrar_evento_ciclo_vida_assinatura(
                        db,
                        barbearia=barbearia,
                        tipo_evento="checkout.session.completed",
                        origem="stripe_checkout",
                        estado_anterior=estado_anterior_checkout,
                        referencia_externa=(
                            objeto.get("id")
                            or subscription_id
                        ),
                        detalhes={
                            "payment_status": payment_status,
                            "subscription_id": subscription_id,
                            "customer_id": customer_id,
                        },
                    )

        registro.status = "processado"
        registro.processado_em = datetime.now(
            UTC
        ).replace(tzinfo=None)

        db.commit()

    except Exception:
        db.rollback()
        raise

    return {
        "recebido": True,
    }
