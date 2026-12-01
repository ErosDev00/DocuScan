"""Configuration de l'application (variables d'environnement).

Ces valeurs sont les valeurs par défaut au démarrage. Certaines limites (taille max,
langues OCR, conservation...) peuvent ensuite être modifiées par un administrateur :
elles sont alors stockées en base (voir app/core/runtime_settings.py).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

INSECURE_DEFAULT_SECRET = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # Environnement
    env: str = "dev"  # dev | prod | test
    log_level: str = "INFO"
    default_language: str = "fr"  # langue des messages sans en-tête Accept-Language

    # Services
    database_url: str = "postgresql+psycopg://docuscan:docuscan@localhost:5432/docuscan"
    redis_url: str = "redis://localhost:6379/0"
    queue_mode: str = "rq"  # rq (production) | thread (dev sans worker) | sync (tests)
    queue_name: str = "docuscan"
    thread_workers: int = 2

    # Sécurité
    secret_key: str = INSECURE_DEFAULT_SECRET
    session_ttl_hours: int = 12
    cookie_secure: bool = False  # true derrière HTTPS (obligatoire en production)
    cookie_samesite: str = "lax"
    allowed_origins: str = "http://localhost:8080,http://localhost:5173,http://localhost:8000"
    trust_proxy: bool = False  # lire X-Forwarded-For (uniquement derrière un proxy de confiance)
    allow_registration: bool = True
    admin_email: str | None = None
    admin_password: str | None = None
    min_password_length: int = 10

    # Limitation de débit : "requêtes/fenêtre en secondes"
    rate_limit_enabled: bool = True
    rate_login: str = "10/60"
    rate_register: str = "5/60"
    rate_upload: str = "60/60"
    rate_search: str = "120/60"

    # Stockage
    storage_dir: Path = Path("./data/storage")

    # Limites par défaut (modifiables ensuite par l'administrateur)
    max_upload_mb: int = 25
    max_pages: int = 200
    user_quota_mb: int = 500
    retention_days: int = 0  # 0 = conservation illimitée
    ocr_languages: str = "fra,eng"  # langues autorisées (codes Tesseract)
    default_ocr_language: str = "fra"
    max_image_pixels: int = 80_000_000

    # OCR / traitement
    ocr_dpi: int = 200
    ocr_auto_rotate: bool = True
    ocr_page_timeout: int = 120
    min_native_text_chars: int = 25  # sous ce seuil, une page PDF est traitée par OCR
    low_text_chars: int = 20
    low_confidence: float = 60.0
    job_max_attempts: int = 3
    job_max_seconds: int = 1800
    stale_job_seconds: int = 180
    retry_backoff: str = "10,30,90"

    # Frontend servi par l'API (mode sans Docker). Vide = désactivé.
    frontend_dist: str = ""

    @field_validator("env")
    @classmethod
    def _env(cls, v: str) -> str:
        v = v.lower()
        if v not in {"dev", "prod", "test"}:
            raise ValueError("ENV doit valoir dev, prod ou test")
        return v

    @field_validator("queue_mode")
    @classmethod
    def _queue_mode(cls, v: str) -> str:
        if v not in {"rq", "thread", "sync"}:
            raise ValueError("QUEUE_MODE doit valoir rq, thread ou sync")
        return v

    @property
    def origins(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def ocr_language_list(self) -> list[str]:
        return [x.strip() for x in self.ocr_languages.split(",") if x.strip()]

    @property
    def backoff_list(self) -> list[int]:
        return [int(x) for x in self.retry_backoff.split(",") if x.strip()]

    def validate_for_runtime(self) -> None:
        """Refuse de démarrer en production avec une configuration dangereuse."""
        if self.env == "prod":
            if self.secret_key == INSECURE_DEFAULT_SECRET or len(self.secret_key) < 32:
                raise RuntimeError("SECRET_KEY doit être défini (32 caractères minimum) en production.")
            if not self.cookie_secure:
                raise RuntimeError("COOKIE_SECURE doit valoir true en production (HTTPS obligatoire).")
            if self.queue_mode == "sync":
                raise RuntimeError("QUEUE_MODE=sync est réservé aux tests.")


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
