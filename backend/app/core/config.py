from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Configuración centralizada de la aplicación cargada desde variables de entorno."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_NAME: str = "Proyecto Inventario IA"
    APP_ENV: str = "development"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg://postgres:postgres@localhost:5432/inventario_ia"
    )

    JWT_SECRET_KEY: str = "dev-only-secret-change-in-production-32chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    PASSWORD_RESET_TOKEN_EXPIRE_MINUTES: int = 30

    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "Proyecto Inventario IA"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False
    SMTP_TIMEOUT_SECONDS: int = 10

    EMAIL_FROM_EMAIL: str = ""
    EMAIL_FROM_NAME: str = ""
    RESEND_API_KEY: str = ""
    RESEND_TIMEOUT_SECONDS: int = 10

    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-3.7-flash"

    CORS_ORIGINS: str = "http://localhost,http://10.0.2.2,http://127.0.0.1"
    TRUST_PROXY_HEADERS: bool = False
    REDIS_URL: str = ""
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    RATE_LIMIT_LOGIN_MAX_ATTEMPTS: int = 10
    RATE_LIMIT_REGISTER_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_PASSWORD_RESET_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_REFRESH_MAX_ATTEMPTS: int = 60
    MAX_INVOICE_IMAGE_MB: int = 10
    MIN_DAYS_FOR_ML_FORECAST: int = 7
    DEFAULT_CURRENCY: str = "S/"

    @field_validator("DATABASE_URL")
    @classmethod
    def normalize_database_url(cls, value: str) -> str:
        normalized = value.strip()
        for prefix in ("postgres://", "postgresql://"):
            if normalized.startswith(prefix):
                return "postgresql+psycopg://" + normalized.removeprefix(prefix)
        return normalized

    @property
    def cors_origins_list(self) -> List[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def gemini_enabled(self) -> bool:
        return bool(self.GEMINI_API_KEY and self.GEMINI_API_KEY.strip())

    @property
    def smtp_from_address(self) -> str:
        return self.SMTP_FROM_EMAIL.strip() or self.SMTP_USERNAME.strip()

    @property
    def email_from_address(self) -> str:
        return self.EMAIL_FROM_EMAIL.strip() or self.smtp_from_address

    @property
    def email_from_name(self) -> str:
        return self.EMAIL_FROM_NAME.strip() or self.SMTP_FROM_NAME.strip()

    @property
    def smtp_enabled(self) -> bool:
        return bool(self.SMTP_HOST.strip() and self.smtp_from_address)

    @property
    def resend_enabled(self) -> bool:
        return bool(self.RESEND_API_KEY.strip() and self.email_from_address)

    @property
    def email_enabled(self) -> bool:
        return self.resend_enabled or self.smtp_enabled


@lru_cache
def get_settings() -> Settings:
    return Settings()

