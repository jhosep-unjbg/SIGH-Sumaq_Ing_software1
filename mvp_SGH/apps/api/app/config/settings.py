
"""
Configuración central de la aplicación.
Carga y valida las variables de entorno.
"""

from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
    env_file=".env",
    case_sensitive=True,
    extra="ignore",
    env_ignore_empty=True,
)

    # App
    APP_NAME: str = "SUMAQ Hotel API"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # CORS
    CORS_ORIGINS: List[str] = [
        "http://localhost:3000",
        "http://localhost:5173",
    ]

    # Database (PostgreSQL Primary)
    DATABASE_URL: str = Field(min_length=1)

    # PostgreSQL Replica (optional)
    DATABASE_READ_URL: str | None = None

    # JWT / Auth
    JWT_PUBLIC_KEY_PATH: str = "keys/public.pem"
    JWT_ALGORITHM: str = "RS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=30, gt=0)

    # Multi-tenant
    TENANT_HEADER: str = "X-Tenant-ID"

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        if not value.startswith("postgresql+asyncpg://"):
            raise ValueError(
                "DATABASE_URL must use the postgresql+asyncpg:// scheme"
            )
        return value

    @field_validator("DATABASE_READ_URL")
    @classmethod
    def validate_read_database_url(
        cls, value: str | None
    ) -> str | None:
        if value is not None and not value.startswith("postgresql+asyncpg://"):
            raise ValueError(
                "DATABASE_READ_URL must use the postgresql+asyncpg:// scheme"
            )
        return value


settings = Settings()
