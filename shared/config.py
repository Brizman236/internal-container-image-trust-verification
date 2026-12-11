"""Configuration centralisée, chargée depuis l'environnement et .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    """Configuration commune aux trois services.

    Les chemins relatifs sont résolus par rapport à la racine du projet, pas au
    répertoire courant. Les secrets n'ont volontairement pas de valeur par défaut.
    """

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Services administratifs — Lab 1"
    environment: str = "development"

    database_path: Path = PROJECT_ROOT / "data" / "lab1.db"
    upload_dir: Path = PROJECT_ROOT / "data" / "uploads"

    internal_jwt_secret: str
    internal_jwt_ttl_seconds: int = 300
    internal_jwt_issuer: str = "service-requests"
    internal_jwt_audience: str = "lab-internal"

    session_cookie_name: str = "lab1_session"
    session_ttl_hours: int = 8
    cookie_secure: bool = False
    csrf_header_name: str = "X-CSRF-Token"

    requests_service_url: str = "http://127.0.0.1:8001"
    documents_service_url: str = "http://127.0.0.1:8002"
    notifications_service_url: str = "http://127.0.0.1:8003"
    http_timeout_seconds: float = 5.0

    max_upload_mb: int = 10
    allowed_upload_extensions: str = "pdf,png,jpg,jpeg,txt"

    demo_password: str = "Demo123!"
    log_level: str = "INFO"

    service_host: str = "127.0.0.1"
    requests_port: int = 8001
    documents_port: int = 8002
    notifications_port: int = 8003

    @field_validator("database_path", "upload_dir", mode="after")
    @classmethod
    def resolve_project_path(cls, value: Path) -> Path:
        if not value.is_absolute():
            return (PROJECT_ROOT / value).resolve()
        return value

    @field_validator("internal_jwt_secret")
    @classmethod
    def require_long_secret(cls, value: str) -> str:
        if len(value) < 16:
            raise ValueError("INTERNAL_JWT_SECRET doit contenir au moins 16 caractères")
        return value

    @property
    def allowed_extensions_set(self) -> set[str]:
        return {
            ext.strip().lower().lstrip(".")
            for ext in self.allowed_upload_extensions.split(",")
            if ext.strip()
        }

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    """Configuration singleton pour les points d'entrée réels.

    Les tests construisent directement ``Settings(...)`` afin de ne pas dépendre
    du fichier .env ni du cache.
    """

    return Settings()  # type: ignore[call-arg]
