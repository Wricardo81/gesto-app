from functools import lru_cache
from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parent
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):

    # Verificacao de clientes por OTP.
    # Valores obrigatorios para habilitar o fluxo real.
    cliente_otp_secret_key: str | None = None
    whatsapp_otp_phone_number_id: str | None = None
    whatsapp_otp_template_name: str | None = None

    backend_public_url: str = "http://127.0.0.1:8000"
    frontend_public_url: str = "http://127.0.0.1:5500/frontend"
    app_env: str = "development"

    # Ambiente

    # Banco de dados
    database_url: str = "sqlite:///./gesto.db"
    database_direct_url: str = ""

    # JWT
    jwt_secret_key: str | None = None
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7

    # Administrador Mestre do SaaS
    saas_admin_email: str = ""
    saas_admin_password_hash: str = ""

    # Frontend autorizado a consumir a API
    cors_origins: str = (
        "http://127.0.0.1:5500,"
        "http://localhost:5500"
    )

    # Stripe
    stripe_secret_key: str | None = None
    stripe_webhook_secret: str | None = None

    stripe_price_mensal: str | None = None
    stripe_price_trimestral: str | None = None
    stripe_price_anual: str | None = None

    stripe_price_essencial: str | None = None
    stripe_price_essencial_trimestral: str | None = None
    stripe_price_essencial_semestral: str | None = None
    stripe_price_essencial_anual: str | None = None

    stripe_price_profissional: str | None = None
    stripe_price_profissional_trimestral: str | None = None
    stripe_price_profissional_semestral: str | None = None
    stripe_price_profissional_anual: str | None = None

    stripe_price_empresa: str | None = None
    stripe_price_empresa_trimestral: str | None = None
    stripe_price_empresa_semestral: str | None = None
    stripe_price_empresa_anual: str | None = None

    supabase_url: str | None = None
    supabase_service_role_key: str | None = None
    supabase_storage_bucket: str = "branding"

    # Mercado Pago
    mercado_pago_access_token: str | None = None
    mercado_pago_webhook_secret: str | None = None
    mercado_pago_notification_url: str | None = None

    # WhatsApp Cloud API / Meta
    whatsapp_verify_token: str | None = None
    whatsapp_app_secret: str | None = None
    whatsapp_access_token: str | None = None
    whatsapp_graph_api_version: str | None = None
    whatsapp_graph_api_base_url: str = "https://graph.facebook.com"
    whatsapp_http_timeout_seconds: int = 20
    whatsapp_transport_mode: str = "fake"

    # Web Push / VAPID
    vapid_public_key: str | None = None
    vapid_private_key: str | None = None
    vapid_subject: str = "mailto:contato@engenhariadebits.com.br"

    # Trial / Teste gratuito
    trial_dias_padrao: int = 7
    trial_limite_agendamentos: int = 30

    # Frontend
    frontend_base_url: str = "http://127.0.0.1:5500/frontend"


    # Email / recuperacao de senha
    email_transport_mode: str = "fake"
    resend_api_key: str | None = None
    password_reset_email_from: str = ""
    email_http_timeout_seconds: int = 15

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @model_validator(mode="after")
    def validar_configuracao_producao(self) -> "Settings":
        ambiente = self.app_env.strip().lower()

        if ambiente != "production":
            return self

        database_url = self.database_url.strip()

        if not database_url:
            raise ValueError(
                "DATABASE_URL e obrigatoria em production."
            )

        if database_url.lower().startswith("sqlite"):
            raise ValueError(
                "SQLite nao e permitido em production. "
                "Configure DATABASE_URL com PostgreSQL."
            )

        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [
            origem.strip()
            for origem in self.cors_origins.split(",")
            if origem.strip()
        ]

    # Credenciais temporarias de acesso individual.
    # Nao reutilizar a chave OTP ou JWT.
    cliente_final_confirmacao_base_url: str | None = None
    cliente_final_recuperacao_base_url: str | None = None

    cliente_acesso_individual_secret_key: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
