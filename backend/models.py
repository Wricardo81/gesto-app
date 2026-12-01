from sqlalchemy import Boolean, CheckConstraint, Column, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text

from database import Base
from datetime import UTC, datetime


# ==========================================
# 0. TABELA MESTRE DE CLIENTES (O SAAS)
# ==========================================

# BITSAGENDA_STRIPE_RESERVA_CHECKOUT_V1
class ReservaCheckoutStripe(Base):
    """
    Uma reserva persistente por empresa.

    Modelo preparatorio: a tabela ainda precisa de migration.
    Nao concede acesso e nao confirma pagamentos.
    """

    __tablename__ = "stripe_checkout_reservas"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_id",
            name="uq_stripe_checkout_reserva_barbearia",
        ),
        UniqueConstraint(
            "tentativa_id",
            name="uq_stripe_checkout_reserva_tentativa",
        ),
        UniqueConstraint('stripe_checkout_session_id', name='uq_stripe_checkout_reserva_sessao'),
)

    id = Column(Integer, primary_key=True)

    barbearia_id = Column(
        Integer,
        ForeignKey("barbearias.id"),
        nullable=False,
    )

    tentativa_id = Column(String(64), nullable=False)

    # BITSAGENDA_STRIPE_RESERVA_FINGERPRINT_V1
    payload_fingerprint = Column(
        String(64),
        nullable=False,
    )

    estado = Column(
        String(24),
        nullable=False,
        default="reservado",
    )

    stripe_checkout_session_id = Column(
        String,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
    )

    atualizado_em = Column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        onupdate=lambda: datetime.now(UTC).replace(tzinfo=None),
    )

    expira_em = Column(DateTime, nullable=True)


class Barbearia(Base):
    __tablename__ = "barbearias"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String, index=True)
    slug = Column(String, unique=True, index=True)
    plano_ativo = Column(Boolean, default=False)
    acesso_bloqueado_admin = Column(
        Boolean,
        nullable=True,
        default=False,
    )
    email = Column(String, unique=True, index=True, nullable=True)
    senha_hash = Column(String, nullable=True)

    plano_nome = Column(String, default="Profissional", nullable=False)
    valor_mensal = Column(Float, default=0.0, nullable=False)

    status_pagamento = Column(String, default="em_dia", nullable=False)
    vencimento_plano = Column(Date, nullable=True)
    dias_tolerancia = Column(Integer, default=3, nullable=False)

    ultimo_pagamento_em = Column(DateTime, nullable=True)

    gateway_pagamento = Column(
    String(40),
    nullable=True,
    )

    plano_codigo = Column(
        String(40),
        nullable=True,
    )

    plano_periodicidade = Column(
        String(40),
        nullable=True,
    )

    status_assinatura = Column(
        String(40),
        default="trial",
        nullable=False,
    )

    stripe_customer_id = Column(
        String,
        nullable=True,
        index=True,
    )

    stripe_subscription_id = Column(
        String,
        nullable=True,
        index=True,
    )

    stripe_checkout_session_id = Column(
        String,
        nullable=True,
        index=True,
    )

    assinatura_iniciada_em = Column(
        DateTime,
        nullable=True,
    )

    assinatura_renova_em = Column(
        DateTime,
        nullable=True,
    )

    periodo_trial_ate = Column(
        DateTime,
        nullable=True,
    )

    ultima_cobranca_status = Column(
        String(80),
        nullable=True,
    )


# ==========================================
# 1. TABELA DE AGENDAMENTOS
# ==========================================
class Agendamento(Base):
    __tablename__ = "agendamentos"

    __table_args__ = (
        Index(
            "uq_agendamentos_slot_ativo",
            "barbearia_slug",
            "profissional",
            "data",
            "horario",
            unique=True,
            postgresql_where=text("status <> 'cancelado'"),
            sqlite_where=text("status <> 'cancelado'"),
        ),
        UniqueConstraint(
            "agendamento_origem_id",
            name="uq_agendamentos_agendamento_origem_id",
        ),
        CheckConstraint(
            "profissional_id IS NULL OR "
            "(barbearia_slug IS NOT NULL "
            "AND trim(barbearia_slug) <> '')",
            name="ck_agendamentos_profissional_id_tenant_valido",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    codigo_publico = Column(String, unique=True, index=True, nullable=True)
    barbearia_slug = Column(String, index=True)
    cliente_nome = Column(String)
    servico = Column(String)

    servico_id = Column(
        Integer,
        ForeignKey(
            "servicos.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )

    horario = Column(String)
    data = Column(Date)
    valor = Column(Float)
    profissional = Column(String)

    profissional_id = Column(
        Integer,
        ForeignKey(
            "profissionais.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )
    telefone_cliente = Column(String, default="")
    status = Column(String, default="confirmado", nullable=False, index=True)

    confirmado_cliente_em = Column(
        DateTime,
        nullable=True,
    )

    confirmacao_cliente_origem = Column(
        String(30),
        nullable=True,
    )

    confirmacao_solicitada_em = Column(
        DateTime,
        nullable=True,
    )

    motivo_cancelamento = Column(String, nullable=True)
    cancelado_por = Column(String, nullable=True)
    cancelado_em = Column(DateTime, nullable=True)
    observacao_interna = Column(String, nullable=True)

    aceita_lembrete_whatsapp = Column(Boolean, default=True)
    aceita_promocoes_whatsapp = Column(Boolean, default=False)

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        nullable=True,
        index=True,
    )

    agendamento_origem_id = Column(
        Integer,
        ForeignKey(
            "agendamentos.id",
            ondelete="SET NULL",
        ),
        nullable=True,
        index=True,
    )



# ==========================================
# 1.1 AVALIACOES POS-ATENDIMENTO
# ==========================================
class AvaliacaoAtendimento(Base):
    __tablename__ = "avaliacoes_atendimentos"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            "agendamento_id",
            name="uq_avaliacao_atendimento_tenant_agendamento",
        ),
        CheckConstraint(
            "nota >= 1 AND nota <= 5",
            name="ck_avaliacao_atendimento_nota_1_5",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    agendamento_id = Column(
        Integer,
        ForeignKey(
            "agendamentos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    nota = Column(
        Integer,
        nullable=False,
    )

    comentario = Column(
        Text,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )


# ==========================================
# 1.2 RECUPERACAO DE AVALIACOES NEGATIVAS
# ==========================================
class RecuperacaoAvaliacao(Base):
    __tablename__ = "recuperacoes_avaliacoes"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            "avaliacao_id",
            name="uq_recuperacao_avaliacao_tenant_avaliacao",
        ),
        CheckConstraint(
            "status IN ("
            "'pendente', "
            "'em_contato', "
            "'recuperado', "
            "'nao_recuperado'"
            ")",
            name="ck_recuperacao_avaliacao_status",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    avaliacao_id = Column(
        Integer,
        ForeignKey(
            "avaliacoes_atendimentos.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    status = Column(
        String(30),
        default="pendente",
        nullable=False,
        index=True,
    )

    iniciado_em = Column(
        DateTime,
        nullable=True,
    )

    concluido_em = Column(
        DateTime,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        onupdate=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )


# ==========================================
# 2. TABELA DE SERVIÇOS
# ==========================================
class ServicoBarbearia(Base):
    __tablename__ = "servicos"

    id = Column(Integer, primary_key=True, index=True)
    barbearia_slug = Column(String, index=True)
    nome = Column(String)
    preco = Column(Float)
    duracao = Column(Integer)


# ==========================================
# 3. TABELA DE CONFIGURAÇÕES
# ==========================================
class ConfiguracaoAgenda(Base):
    __tablename__ = "configuracoes"

    id = Column(Integer, primary_key=True, index=True)
    barbearia_slug = Column(String, index=True)

    hora_abertura = Column(Integer, default=9)
    hora_fechamento = Column(Integer, default=18)
    limite_cancelamento_horas = Column(Integer, default=3, nullable=False)
    cor_tema = Column(String, default="#f59e0b")
    cor_fundo = Column(String, default="#0f172a")
    endereco = Column(String, default="")
    logo_url = Column(String, default="")
    instrucoes = Column(String, default="")
    telefone = Column(String, default="")

    nome_publico = Column(String, nullable=True)
    logomarca_url = Column(String, nullable=True)

    whatsapp_comercial = Column(String, nullable=True)
    instagram_url = Column(String, nullable=True)
    facebook_url = Column(String, nullable=True)
    tiktok_url = Column(String, nullable=True)
    site_url = Column(String, nullable=True)
    google_maps_url = Column(String, nullable=True)

    mensagem_publica = Column(String, nullable=True)
    captar_whatsapp_lembretes = Column(Boolean, default=True)
    captar_whatsapp_promocoes = Column(Boolean, default=False)


# ==========================================
# 4. TABELA DA EQUIPE
# ==========================================
class Profissional(Base):
    __tablename__ = "profissionais"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            "id",
            name="uq_profissionais_tenant_id",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    barbearia_slug = Column(String, index=True)
    nome = Column(String)

    comissao_tipo = Column(String, default="nenhuma", nullable=False)
    comissao_valor = Column(Float, default=0.0, nullable=False)




class ComissaoAtendimento(Base):
    __tablename__ = "comissoes_atendimentos"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            "agendamento_id",
            name="uq_comissao_atendimento_tenant_agendamento",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    barbearia_slug = Column(
        String,
        index=True,
        nullable=False,
    )

    agendamento_id = Column(
        Integer,
        index=True,
        nullable=False,
    )

    profissional_nome = Column(
        String,
        index=True,
        nullable=False,
    )

    servico = Column(
        String,
        nullable=True,
    )

    valor_atendimento = Column(
        Float,
        nullable=False,
    )

    comissao_tipo = Column(
        String,
        nullable=False,
    )

    comissao_regra_valor = Column(
        Float,
        nullable=False,
    )

    valor_comissao = Column(
        Float,
        nullable=False,
    )

    status = Column(
        String,
        default="pendente",
        nullable=False,
        index=True,
    )

    repasse_id = Column(
        Integer,
        nullable=True,
        index=True,
    )

    gerado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        nullable=False,
    )

    pago_em = Column(
        DateTime,
        nullable=True,
    )


class RepasseProfissional(Base):
    __tablename__ = "repasses_profissionais"

    id = Column(Integer, primary_key=True, index=True)

    barbearia_slug = Column(
        String,
        index=True,
        nullable=False,
    )

    profissional_nome = Column(
        String,
        index=True,
        nullable=False,
    )

    valor = Column(
        Float,
        nullable=False,
    )

    periodo_inicio = Column(
        Date,
        nullable=True,
    )

    periodo_fim = Column(
        Date,
        nullable=True,
    )

    observacao = Column(
        String,
        nullable=True,
    )

    registrado_por = Column(
        String,
        nullable=True,
    )

    pago_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        nullable=False,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(tzinfo=None),
        nullable=False,
    )


class ServicoProfissional(Base):
    __tablename__ = "servico_profissionais"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            "servico_id",
            "profissional_id",
            name="uq_servico_profissional_tenant",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    barbearia_slug = Column(String, index=True, nullable=False)
    servico_id = Column(Integer, ForeignKey("servicos.id"), index=True, nullable=False)
    profissional_id = Column(Integer, ForeignKey("profissionais.id"), index=True, nullable=False)
    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)


class UsuarioOperacional(Base):
    __tablename__ = "usuarios_operacionais"

    id = Column(Integer, primary_key=True, index=True)
    barbearia_slug = Column(String, index=True, nullable=False)
    nome = Column(String, nullable=False)
    email = Column(String, index=True, nullable=False)
    senha_hash = Column(String, nullable=False)
    papel = Column(String, default="prestador", nullable=False)
    permissoes_json = Column(String, default="[]", nullable=False)
    profissional_nome = Column(String, nullable=True)
    ativo = Column(Boolean, default=True, nullable=False)
    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        nullable=False,
    )


# ==========================================
# AUTH 2.0 - TOKENS DE RECUPERACAO DE SENHA
# ==========================================
class TokenRecuperacaoSenha(Base):
    __tablename__ = "tokens_recuperacao_senha"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_id = Column(
        Integer,
        ForeignKey("barbearias.id"),
        nullable=False,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    email = Column(
        String,
        nullable=False,
        index=True,
    )

    token_hash = Column(
        String(64),
        unique=True,
        nullable=False,
        index=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(
            tzinfo=None
        ),
        nullable=False,
    )

    expira_em = Column(
        DateTime,
        nullable=False,
        index=True,
    )

    usado_em = Column(
        DateTime,
        nullable=True,
        index=True,
    )


class BloqueioAgenda(Base):
    __tablename__ = "bloqueios_agenda"

    id = Column(Integer, primary_key=True, index=True)

    barbearia_slug = Column(String, index=True, nullable=False)

    # Se profissional for None ou vazio, o bloqueio vale para todos.
    profissional = Column(String, index=True, nullable=True)

    data = Column(Date, index=True, nullable=False)

    # Para bloqueio parcial.
    horario_inicio = Column(String, nullable=True)
    horario_fim = Column(String, nullable=True)

    # Se True, bloqueia o dia inteiro.
    dia_inteiro = Column(Boolean, default=False, nullable=False)

    motivo = Column(String, nullable=True)

    criado_em = Column(DateTime, default=datetime.utcnow, nullable=False)


class AvisoPlataforma(Base):
    __tablename__ = "avisos_plataforma"

    __table_args__ = (
        CheckConstraint(
            "prioridade IN ('normal', 'alta', 'critica')",
            name="ck_avisos_plataforma_prioridade",
        ),
        CheckConstraint(
            "segmentacao_audiencia IN "
            "('sem_segmentacao', 'produto')",
            name="ck_avisos_plataforma_segmentacao_audiencia",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    titulo = Column(
        String(160),
        nullable=False,
    )

    mensagem = Column(
        Text,
        nullable=False,
    )

    tipo = Column(
        String(40),
        default="info",
        nullable=False,
    )

    prioridade = Column(
        String(20),
        default="normal",
        nullable=False,
        index=True,
    )

    segmentacao_audiencia = Column(
        String(30),
        default="sem_segmentacao",
        nullable=False,
        index=True,
    )

    tenant_slug = Column(
        String,
        index=True,
        nullable=True,
    )

    ativo = Column(
        Boolean,
        default=True,
        nullable=False,
    )

    global_para_todos = Column(
        Boolean,
        default=True,
        nullable=False,
    )

    fixado = Column(
        Boolean,
        default=False,
        nullable=False,
    )

    dispensavel = Column(
        Boolean,
        default=True,
        nullable=False,
    )

    data_inicio = Column(
        Date,
        nullable=True,
    )

    data_fim = Column(
        Date,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )


class AvisoDispensadoTenant(Base):
    __tablename__ = "avisos_dispensados_tenant"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    aviso_id = Column(
        Integer,
        ForeignKey("avisos_plataforma.id"),
        index=True,
        nullable=False,
    )

    tenant_slug = Column(
        String,
        index=True,
        nullable=False,
    )

    dispensado_em = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "aviso_id",
            "tenant_slug",
            name="uq_aviso_dispensado_tenant",
        ),
    )


class AvisoLidoTenant(Base):
    __tablename__ = "avisos_lidos_tenant"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    aviso_id = Column(
        Integer,
        ForeignKey(
            "avisos_plataforma.id",
            ondelete="CASCADE",
        ),
        index=True,
        nullable=False,
    )

    tenant_slug = Column(
        String,
        index=True,
        nullable=False,
    )

    lido_em = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "aviso_id",
            "tenant_slug",
            name="uq_aviso_lido_tenant",
        ),
    )


class ChamadoSuporte(Base):
    __tablename__ = "chamados_suporte"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    tenant_slug = Column(
        String,
        index=True,
        nullable=False,
    )

    tipo = Column(
        String(40),
        default="erro",
        nullable=False,
    )

    titulo = Column(
        String(160),
        nullable=False,
    )

    descricao = Column(
        Text,
        nullable=False,
    )

    status = Column(
        String(40),
        default="aberto",
        nullable=False,
    )

    pagina_origem = Column(
        String,
        nullable=True,
    )

    contato_nome = Column(
        String(120),
        nullable=True,
    )

    contato_email = Column(
        String(160),
        nullable=True,
    )

    resposta_suporte = Column(
        Text,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=datetime.utcnow,
        nullable=False,
    )

    resolvido_em = Column(
        DateTime,
        nullable=True,
    )

class FilaEspera(Base):
    __tablename__ = "fila_espera"

    id = Column(Integer, primary_key=True, index=True)
    barbearia_slug = Column(String, index=True, nullable=False)

    cliente_nome = Column(String, nullable=False)
    telefone_cliente = Column(String, nullable=False)

    servico = Column(String, nullable=False)
    profissional_preferido = Column(String, nullable=True)

    data_desejada = Column(Date, nullable=True)
    periodo_preferido = Column(String, nullable=True)

    prioridade = Column(String, default="normal", nullable=False)
    status = Column(String, default="aguardando", nullable=False)

    observacao = Column(Text, nullable=True)
    origem = Column(String, default="agenda_publica", nullable=False)

    chamado_em = Column(DateTime, nullable=True)
    agendado_em = Column(DateTime, nullable=True)
    cancelado_em = Column(DateTime, nullable=True)
    expirado_em = Column(DateTime, nullable=True)

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        nullable=False,
    )
    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        onupdate=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        nullable=False,
    )


# ==========================================
# CRM - HISTORICO DE INTERACOES
# ==========================================
class InteracaoClienteCRM(Base):
    __tablename__ = "interacoes_clientes_crm"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        index=True,
        nullable=False,
    )

    telefone_cliente = Column(
        String,
        index=True,
        nullable=False,
    )

    cliente_nome = Column(
        String,
        nullable=True,
    )

    tipo = Column(
        String(40),
        index=True,
        nullable=False,
    )

    canal = Column(
        String(30),
        default="whatsapp",
        nullable=False,
    )

    origem = Column(
        String(40),
        default="crm_admin",
        nullable=False,
    )

    usuario_nome = Column(
        String,
        nullable=True,
    )

    usuario_email = Column(
        String,
        nullable=True,
    )

    usuario_papel = Column(
        String(40),
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
        index=True,
    )

# ==========================================
# WHATSAPP BOOKING - SESSAO CONVERSACIONAL
# ==========================================
class SessaoBookingWhatsApp(Base):
    __tablename__ = "sessoes_booking_whatsapp"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        index=True,
        nullable=False,
    )

    telefone_cliente = Column(
        String,
        index=True,
        nullable=False,
    )

    status = Column(
        String(30),
        default="ativa",
        nullable=False,
        index=True,
    )

    etapa = Column(
        String(50),
        default="inicio",
        nullable=False,
        index=True,
    )

    cliente_nome = Column(
        String,
        nullable=True,
    )

    servico = Column(
        String,
        nullable=True,
    )

    profissional = Column(
        String,
        nullable=True,
    )

    data = Column(
        Date,
        nullable=True,
    )

    horario = Column(
        String(10),
        nullable=True,
    )

    canal = Column(
        String(30),
        default="whatsapp",
        nullable=False,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        onupdate=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    expira_em = Column(
        DateTime,
        nullable=False,
        index=True,
    )

# ==========================================
# WHATSAPP - IDENTIDADE TECNICA DO TENANT
# ==========================================
class IntegracaoWhatsAppTenant(Base):
    __tablename__ = "integracoes_whatsapp"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            name="uq_integracao_whatsapp_tenant",
        ),
        UniqueConstraint(
            "phone_number_id",
            name="uq_integracao_whatsapp_phone_number_id",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    phone_number_id = Column(
        String(120),
        nullable=False,
        index=True,
    )

    business_account_id = Column(
        String(120),
        nullable=True,
        index=True,
    )

    numero_exibicao = Column(
        String(40),
        nullable=True,
    )

    ativo = Column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        onupdate=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

# ==========================================
# WHATSAPP - IDEMPOTENCIA DE EVENTOS
# ==========================================
class EventoWhatsAppRecebido(Base):
    __tablename__ = "eventos_whatsapp_recebidos"

    __table_args__ = (
        UniqueConstraint(
            "provedor",
            "message_id",
            name="uq_evento_whatsapp_provedor_message_id",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    provedor = Column(
        String(40),
        nullable=False,
        index=True,
    )

    message_id = Column(
        String(200),
        nullable=False,
        index=True,
    )

    phone_number_id = Column(
        String(120),
        nullable=False,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=True,
        index=True,
    )

    telefone_cliente = Column(
        String(40),
        nullable=False,
        index=True,
    )

    status = Column(
        String(30),
        nullable=False,
        default="processando",
        index=True,
    )

    resposta_json = Column(
        Text,
        nullable=True,
    )

    erro = Column(
        Text,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    processado_em = Column(
        DateTime,
        nullable=True,
    )


# ==========================================
# WHATSAPP - OUTBOX DURAVEL
# ==========================================
class OutboxMensagemWhatsApp(Base):
    __tablename__ = "outbox_mensagens_whatsapp"

    __table_args__ = (
        UniqueConstraint(
            "provedor",
            "chave_idempotencia",
            name="uq_outbox_whatsapp_provedor_chave",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    provedor = Column(
        String(40),
        nullable=False,
        index=True,
    )

    chave_idempotencia = Column(
        String(240),
        nullable=False,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    phone_number_id = Column(
        String(120),
        nullable=False,
        index=True,
    )

    telefone_destino = Column(
        String(40),
        nullable=False,
        index=True,
    )

    texto = Column(
        Text,
        nullable=False,
    )

    status = Column(
        String(30),
        nullable=False,
        default="pendente",
        index=True,
    )

    tentativas = Column(
        Integer,
        nullable=False,
        default=0,
    )

    provider_message_id = Column(
        String(240),
        nullable=True,
        index=True,
    )

    ultimo_erro = Column(
        Text,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        onupdate=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    enviado_em = Column(
        DateTime,
        nullable=True,
    )


    processando_desde = Column(
        DateTime,
        nullable=True,
        index=True,
    )

    proxima_tentativa_em = Column(
        DateTime,
        nullable=True,
        index=True,
    )

# ==========================================================
# ESTOQUE_MODELS_V1
# ==========================================================

class ProdutoEstoque(Base):
    __tablename__ = "estoque_produtos"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            "nome",
            name="uq_estoque_produto_tenant_nome",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    nome = Column(
        String(160),
        nullable=False,
    )

    sku = Column(
        String(80),
        nullable=True,
    )

    unidade = Column(
        String(30),
        default="un",
        nullable=False,
    )

    quantidade_atual = Column(
        Float,
        default=0.0,
        nullable=False,
    )

    estoque_minimo = Column(
        Float,
        default=0.0,
        nullable=False,
    )

    ativo = Column(
        Boolean,
        default=True,
        nullable=False,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        onupdate=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        nullable=False,
    )


class MovimentacaoEstoque(Base):
    __tablename__ = "estoque_movimentacoes"

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    produto_id = Column(
        Integer,
        ForeignKey("estoque_produtos.id"),
        nullable=False,
        index=True,
    )

    tipo = Column(
        String(20),
        nullable=False,
        index=True,
    )

    quantidade = Column(
        Float,
        nullable=False,
    )

    saldo_anterior = Column(
        Float,
        nullable=False,
    )

    saldo_atual = Column(
        Float,
        nullable=False,
    )

    motivo = Column(
        String(255),
        nullable=True,
    )

    registrado_por = Column(
        String(160),
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(UTC).replace(
            tzinfo=None
        ),
        nullable=False,
        index=True,
    )

# ==========================================
# AUDIENCIA - ENGENHARIA DE BITS
# ==========================================
class AudienciaEngenhariaBits(Base):
    __tablename__ = "audiencia_engenharia_bits"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_id",
            name="uq_audiencia_engenharia_bits_barbearia",
        ),
        CheckConstraint(
            "status IN ('pendente', 'ativo', 'revogado')",
            name="ck_audiencia_engenharia_bits_status",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_id = Column(
        Integer,
        ForeignKey(
            "barbearias.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    email = Column(
        String(320),
        nullable=True,
        index=True,
    )

    whatsapp = Column(
        String(40),
        nullable=True,
        index=True,
    )

    aceita_email = Column(
        Boolean,
        default=False,
        nullable=False,
    )

    aceita_whatsapp = Column(
        Boolean,
        default=False,
        nullable=False,
    )

    aceita_comunicacoes_produto = Column(
        Boolean,
        default=False,
        nullable=False,
    )

    origem = Column(
        String(60),
        default="cadastro_saas",
        nullable=False,
        index=True,
    )

    status = Column(
        String(20),
        default="pendente",
        nullable=False,
        index=True,
    )

    consentimento_origem = Column(
        String(60),
        nullable=True,
        index=True,
    )

    consentido_em = Column(
        DateTime,
        nullable=True,
    )

    revogado_em = Column(
        DateTime,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        onupdate=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

# ==========================================
# SAAS - CICLO DE VIDA DA ASSINATURA
# ==========================================
class EventoStripeRecebido(Base):
    __tablename__ = "eventos_stripe_recebidos"

    __table_args__ = (
        UniqueConstraint(
            "stripe_event_id",
            name="uq_evento_stripe_event_id",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    stripe_event_id = Column(
        String(200),
        nullable=False,
    )

    tipo_evento = Column(
        String(120),
        nullable=False,
        index=True,
    )

    status = Column(
        String(30),
        nullable=False,
        default="processando",
        index=True,
    )

    criado_stripe_em = Column(
        DateTime,
        nullable=True,
    )

    recebido_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    processado_em = Column(
        DateTime,
        nullable=True,
    )

    erro = Column(
        Text,
        nullable=True,
    )


class EventoCicloVidaAssinatura(Base):
    __tablename__ = "eventos_ciclo_vida_assinatura"

    __table_args__ = (
        CheckConstraint(
            "tipo_evento <> ''",
            name="ck_evento_ciclo_vida_tipo_nao_vazio",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_id = Column(
        Integer,
        ForeignKey(
            "barbearias.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    tenant_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    tipo_evento = Column(
        String(60),
        nullable=False,
        index=True,
    )

    origem = Column(
        String(60),
        nullable=False,
        index=True,
    )

    status_assinatura_anterior = Column(
        String(40),
        nullable=True,
    )

    status_assinatura_novo = Column(
        String(40),
        nullable=True,
    )

    status_pagamento_anterior = Column(
        String(40),
        nullable=True,
    )

    status_pagamento_novo = Column(
        String(40),
        nullable=True,
    )

    plano_codigo_anterior = Column(
        String(40),
        nullable=True,
    )

    plano_codigo_novo = Column(
        String(40),
        nullable=True,
    )

    plano_periodicidade_anterior = Column(
        String(40),
        nullable=True,
    )

    plano_periodicidade_novo = Column(
        String(40),
        nullable=True,
    )

    plano_ativo_anterior = Column(
        Boolean,
        nullable=True,
    )

    plano_ativo_novo = Column(
        Boolean,
        nullable=True,
    )

    valor_mensal_anterior = Column(
        Float,
        nullable=True,
    )

    valor_mensal_novo = Column(
        Float,
        nullable=True,
    )

    referencia_externa = Column(
        String(200),
        nullable=True,
        index=True,
    )

    detalhes = Column(
        Text,
        nullable=True,
    )

    ocorrido_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
        index=True,
    )


# ==========================================
# SAAS - ACOES DE RECUPERACAO / RETENCAO
# ==========================================
class AcaoRecuperacaoSaas(Base):
    __tablename__ = "acoes_recuperacao_saas"

    __table_args__ = (
        CheckConstraint(
            "status IN ("
            "'pendente', "
            "'em_andamento', "
            "'concluida', "
            "'sem_sucesso'"
            ")",
            name="ck_acoes_recuperacao_saas_status",
        ),
        CheckConstraint(
            "canal IN ("
            "'interno', "
            "'email', "
            "'whatsapp', "
            "'telefone'"
            ")",
            name="ck_acoes_recuperacao_saas_canal",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_id = Column(
        Integer,
        ForeignKey(
            "barbearias.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    tenant_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    status = Column(
        String(30),
        default="pendente",
        nullable=False,
        index=True,
    )

    canal = Column(
        String(30),
        default="interno",
        nullable=False,
    )

    motivo = Column(
        String(160),
        nullable=False,
    )

    observacao = Column(
        Text,
        nullable=True,
    )

    criado_por = Column(
        String(160),
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
        index=True,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        onupdate=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    concluido_em = Column(
        DateTime,
        nullable=True,
    )

# ==========================================
# PWA - PUSH SUBSCRIPTIONS
# ==========================================
class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    __table_args__ = (
        UniqueConstraint(
            "endpoint",
            name="uq_push_subscriptions_endpoint",
        ),
        CheckConstraint(
            "contexto IN ('admin', 'cliente', 'saas')",
            name="ck_push_subscriptions_contexto",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_id = Column(
        Integer,
        ForeignKey(
            "barbearias.id",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )

    endpoint = Column(
        Text,
        nullable=False,
    )

    p256dh = Column(
        Text,
        nullable=False,
    )

    auth = Column(
        Text,
        nullable=False,
    )

    contexto = Column(
        String(20),
        default="admin",
        nullable=False,
        index=True,
    )

    user_agent = Column(
        String(500),
        nullable=True,
    )

    ativo = Column(
        Boolean,
        default=True,
        nullable=False,
        index=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        onupdate=lambda: datetime.now(
            UTC
        ).replace(tzinfo=None),
        nullable=False,
    )

# ==========================================
# PUSH - OUTBOX DURAVEL
# ==========================================
class OutboxPush(Base):
    __tablename__ = "outbox_push"

    __table_args__ = (
        UniqueConstraint(
            "barbearia_slug",
            "chave_idempotencia",
            name="uq_outbox_push_tenant_chave",
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True,
    )

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    chave_idempotencia = Column(
        String(240),
        nullable=False,
        index=True,
    )

    evento = Column(
        String(80),
        nullable=False,
        index=True,
    )

    agendamento_id = Column(
        Integer,
        nullable=True,
        index=True,
    )

    payload = Column(
        Text,
        nullable=False,
    )

    status = Column(
        String(30),
        nullable=False,
        default="pendente",
        index=True,
    )

    tentativas = Column(
        Integer,
        nullable=False,
        default=0,
    )

    ultimo_erro = Column(
        Text,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(
            tzinfo=None
        ),
        nullable=False,
    )

    atualizado_em = Column(
        DateTime,
        default=lambda: datetime.now(
            UTC
        ).replace(
            tzinfo=None
        ),
        nullable=False,
    )

    enviado_em = Column(
        DateTime,
        nullable=True,
    )

    processando_desde = Column(
        DateTime,
        nullable=True,
        index=True,
    )

    proxima_tentativa_em = Column(
        DateTime,
        nullable=True,
        index=True,
    )


# ==========================================================
# VERIFICACAO DE IDENTIDADE DE CLIENTES - OTP
# ==========================================================

class DesafioVerificacaoCliente(Base):
    __tablename__ = "desafios_verificacao_cliente"

    id = Column(Integer, primary_key=True, index=True)

    barbearia_slug = Column(
        String, nullable=False, index=True
    )

    telefone_cliente = Column(
        String, nullable=False, index=True
    )

    desafio_id = Column(
        String(64), nullable=False, unique=True, index=True
    )

    codigo_hash = Column(
        String(64), nullable=False
    )

    criado_em = Column(
        DateTime, nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )

    expira_em = Column(
        DateTime, nullable=False, index=True
    )

    tentativas = Column(
        Integer, nullable=False, default=0
    )

    usado_em = Column(
        DateTime, nullable=True
    )

    bloqueado_em = Column(
        DateTime, nullable=True
    )


class SessaoVerificadaCliente(Base):
    __tablename__ = "sessoes_verificadas_cliente"

    id = Column(Integer, primary_key=True, index=True)

    barbearia_slug = Column(
        String, nullable=False, index=True
    )

    telefone_cliente = Column(
        String, nullable=False, index=True
    )

    token_hash = Column(
        String(64), nullable=False, unique=True, index=True
    )

    criado_em = Column(
        DateTime, nullable=False,
        default=lambda: datetime.now(UTC).replace(tzinfo=None)
    )

    expira_em = Column(
        DateTime, nullable=False, index=True
    )

    revogado_em = Column(
        DateTime, nullable=True
    )


class CredencialGerenciamentoCliente(Base):
    """
    Credencial individual para gerenciamento de agendamento.

    O token original nunca deve ser persistido.
    Apenas seu hash e seus metadados sao armazenados.
    """

    __tablename__ = "credenciais_gerenciamento_cliente"

    id = Column(Integer, primary_key=True, index=True)

    barbearia_slug = Column(
        String,
        nullable=False,
        index=True,
    )

    agendamento_id = Column(
        Integer,
        ForeignKey("agendamentos.id"),
        nullable=False,
        index=True,
    )

    token_hash = Column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )

    criado_em = Column(
        DateTime,
        nullable=False,
    )

    expira_em = Column(
        DateTime,
        nullable=False,
    )

    revogado_em = Column(
        DateTime,
        nullable=True,
    )


class ContaClienteFinal(Base):
    """
    Identidade global do cliente final do BitsAgenda OS.

    Nao concede acesso administrativo.
    Reservas exigem vinculo de titularidade separado.
    """

    __tablename__ = "contas_clientes_finais"

    id = Column(Integer, primary_key=True, index=True)

    nome = Column(String(160), nullable=False)

    email = Column(
        String(255),
        nullable=False,
        unique=True,
        index=True,
    )

    telefone = Column(String(30), nullable=True)

    senha_hash = Column(String(255), nullable=False)

    email_confirmado_em = Column(DateTime, nullable=True)

    ativo = Column(Boolean, nullable=False, default=True)

    criado_em = Column(DateTime, nullable=False)

    atualizado_em = Column(DateTime, nullable=False)

    sessao_versao = Column(
        Integer,
        nullable=False,
        default=0,
    )


class TokenConfirmacaoEmailCliente(Base):
    """
    Token de confirmacao de e-mail do cliente final.

    Armazena somente o hash do token.
    Nao concede acesso administrativo.
    """

    __tablename__ = "tokens_confirmacao_email_cliente"

    id = Column(Integer, primary_key=True, index=True)

    conta_cliente_id = Column(
        Integer,
        ForeignKey("contas_clientes_finais.id"),
        nullable=False,
        index=True,
    )

    token_hash = Column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )

    criado_em = Column(DateTime, nullable=False)

    expira_em = Column(DateTime, nullable=False)

    utilizado_em = Column(DateTime, nullable=True)


class LimiteLoginClienteFinal(Base):
    """
    Estado persistente de limitacao de login do cliente.

    chave_hash identifica uma conta ou origem sem
    armazenar diretamente email ou endereco IP.

    A atualizacao atomica e a politica de bloqueio
    serao implementadas no servico de autenticacao.
    """

    __tablename__ = "limites_login_cliente_final"

    id = Column(Integer, primary_key=True)

    chave_hash = Column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )

    janela_inicio = Column(DateTime, nullable=False)

    tentativas = Column(
        Integer,
        nullable=False,
        default=0,
    )

    bloqueado_ate = Column(DateTime, nullable=True)


class TokenRecuperacaoSenhaClienteFinal(Base):
    """
    Token de recuperacao da conta do cliente final.

    Armazena somente o hash do token.
    Nao concede acesso administrativo.
    """

    __tablename__ = "tokens_recuperacao_senha_cliente_final"

    id = Column(Integer, primary_key=True)

    conta_cliente_id = Column(
        Integer,
        ForeignKey("contas_clientes_finais.id"),
        nullable=False,
        index=True,
    )

    token_hash = Column(
        String(64),
        nullable=False,
        unique=True,
        index=True,
    )

    criado_em = Column(DateTime, nullable=False)

    expira_em = Column(DateTime, nullable=False)

    utilizado_em = Column(DateTime, nullable=True)

    revogado_em = Column(DateTime, nullable=True)


class VinculoContaAgendamento(Base):
    """
    Vinculo persistente entre conta e agendamento.

    A posse deve ser comprovada pelo servico antes da
    criacao do vinculo. Telefone nao comprova propriedade.
    """

    __tablename__ = "vinculos_contas_agendamentos"

    id = Column(Integer, primary_key=True)

    conta_cliente_id = Column(
        Integer,
        ForeignKey("contas_clientes_finais.id"),
        nullable=False,
        index=True,
    )

    agendamento_id = Column(
        Integer,
        ForeignKey("agendamentos.id"),
        nullable=False,
        unique=True,
        index=True,
    )

    origem_comprovacao = Column(
        String(40),
        nullable=False,
    )

    vinculado_em = Column(
        DateTime,
        nullable=False,
    )


from sqlalchemy import UniqueConstraint as _UniqueConstraintContaEstabelecimento


class VinculoContaEstabelecimento(Base):
    """Relacionamento autorizado entre conta global e estabelecimento."""

    __tablename__ = "vinculos_contas_estabelecimentos"

    __table_args__ = (
        _UniqueConstraintContaEstabelecimento(
            "conta_cliente_id",
            "barbearia_id",
            name="uq_vinculo_conta_estabelecimento",
        ),
    )

    id = Column(Integer, primary_key=True)

    conta_cliente_id = Column(
        Integer,
        ForeignKey("contas_clientes_finais.id"),
        nullable=False,
        index=True,
    )

    barbearia_id = Column(
        Integer,
        ForeignKey("barbearias.id"),
        nullable=False,
        index=True,
    )

    ativo = Column(
        Boolean,
        nullable=False,
        default=False,
    )

    origem_comprovacao = Column(
        String,
        nullable=True,
    )

    criado_em = Column(
        DateTime,
        nullable=False,
    )

    ativado_em = Column(
        DateTime,
        nullable=True,
    )
