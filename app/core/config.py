"""
Configuración global de la aplicación (API 1: cms-core-api).
Utiliza pydantic-settings para cargar variables de entorno con valores por defecto seguros.
"""
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field


class Settings(BaseSettings):
    # Metadatos del servicio
    APP_NAME: str = "cms-core-api"
    APP_VERSION: str = "1.0.0"
    API_V1_PREFIX: str = "/api/v1"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True

    # Base de datos
    # Por defecto SQLite local; en producción se provee la URL de PostgreSQL (Neon)
    DATABASE_URL: str = Field(
        default="sqlite:///./cms_core.db",
        description="URL de conexión a la base de datos (PostgreSQL en prod, SQLite en test/dev)"
    )
    DB_ECHO: bool = False

    # Seguridad y autenticación JWT (R4)
    # Secreto y expiración corta para los tokens de acceso
    JWT_SECRET_KEY: str = Field(
        default="09d25e094faa6ca2556c818166b7a9563b93f7099f6f0f4caa6cf63b88e8d3e7",
        description="Clave secreta para firmar tokens JWT"
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_MINUTES: int = 30  # Expiración corta según regla R4

    # Clave de servicio para comunicación segura inter-APIs (API 2 -> API 1)
    SERVICE_KEY: str = Field(
        default="clave-servicio-secreta-cms-2026",
        description="Clave compartida para autenticar peticiones de servicio con X-Service-Key"
    )

    # Clientes de APIs externas
    API2_URL: str = Field(
        default="http://localhost:3002",
        description="URL base de la API 2 (Generador y Despliegue Astro/Vercel)"
    )
    API3_URL: str = Field(
        default="http://localhost:3003/graphql",
        description="URL del endpoint GraphQL de la API 3 (Métricas GA4 / Search Console)"
    )
    EXTERNAL_API_TIMEOUT_SECONDS: float = 20.0

    # CORS
    CORS_ORIGINS: List[str] = ["*"]

    # Credenciales iniciales para sembrado (Seed)
    ADMIN_EMAIL: str = "admin@blogdev.com"
    ADMIN_PASSWORD: str = "Admin123456!"
    ADMIN_NOMBRE: str = "Administrador del CMS"

    USER_EMAIL: str = "redactor@blogdev.com"
    USER_PASSWORD: str = "Redactor123456!"
    USER_NOMBRE: str = "Redactor Editorial"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )


settings = Settings()
