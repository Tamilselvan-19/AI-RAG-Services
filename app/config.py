from __future__ import annotations

import logging
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent

PLACEHOLDER_JWT_SECRETS = {
    "change-me",
    "changeme",
    "secret",
    "your-secret-key",
    "replace-with-a-random-secret",
    "replace-with-a-random-secret-at-least-32-characters",
}


def _env_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _env_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass
class Settings:
    """Runtime settings. All secrets are read from the environment."""

    database_path: str = "data/app.db"
    jwt_secret: str | None = None
    jwt_expire_seconds: int = 86_400
    cors_origins: tuple[str, ...] = ("*",)
    require_auth: bool = False
    seed_demo_data: bool = False
    llm_timeout_seconds: float = 30.0
    max_upload_mb: float = 10.0
    web_fallback: bool = True
    _ephemeral_jwt_secret: str | None = field(default=None, repr=False)

    @classmethod
    def from_env(cls) -> "Settings":
        database_path = (
            os.getenv("DATABASE_PATH")
            or os.getenv("SQLITE_PATH")
            or ("/tmp/ai-rag.db" if os.getenv("RENDER") else str(BASE_DIR / "data" / "app.db"))
        )

        expire_seconds = _env_int("JWT_EXPIRE_SECONDS", 0)
        if expire_seconds <= 0:
            expire_ms = _env_int("JWT_EXPIRATION_MS", 86_400_000)
            expire_seconds = max(60, expire_ms // 1000)

        cors_raw = os.getenv("ALLOWED_ORIGINS")
        if cors_raw is None:
            # On Render, restrict CORS to the service's own origin by default
            # instead of the local-development wildcard.
            cors_raw = os.getenv("RENDER_EXTERNAL_URL") or "*"
        cors_origins = tuple(origin.strip() for origin in cors_raw.split(",") if origin.strip()) or ("*",)

        settings = cls(
            database_path=database_path,
            jwt_secret=os.getenv("JWT_SECRET") or os.getenv("APP_JWT_SECRET"),
            jwt_expire_seconds=expire_seconds,
            cors_origins=cors_origins,
            require_auth=_env_bool("REQUIRE_AUTH", False),
            seed_demo_data=_env_bool("SEED_DEMO_DATA", False),
            llm_timeout_seconds=_env_float("LLM_TIMEOUT_SECONDS", 30.0),
            max_upload_mb=_env_float("MAX_UPLOAD_MB", 10.0),
            web_fallback=_env_bool("WEB_FALLBACK", True) and not _env_bool("DISABLE_WEB_FALLBACK", False),
        )
        settings.validate_startup_secret()
        return settings

    @property
    def max_upload_bytes(self) -> int:
        return max(1, int(self.max_upload_mb * 1024 * 1024))

    def validate_startup_secret(self) -> None:
        """Refuse placeholder/short JWT secrets; warn when none is configured.

        There is no hard-coded default secret. When JWT_SECRET is unset, the
        app falls back to a random per-process secret for local demos, which
        means tokens stop working on restart. Placeholder values copied from
        .env.example are rejected so a deployment cannot silently keep them.
        """

        secret = self.jwt_secret
        if secret:
            if secret.strip().lower() in PLACEHOLDER_JWT_SECRETS or len(secret) < 32:
                raise RuntimeError(
                    "Refusing to start with a placeholder or short JWT_SECRET. "
                    "Set JWT_SECRET to a random value of at least 32 characters."
                )
            return

        logger.warning(
            "JWT_SECRET is not set; using an ephemeral per-process secret. "
            "Tokens will not survive restarts. Set JWT_SECRET for deployed environments."
        )
        if os.getenv("RENDER") and not self.require_auth:
            logger.warning(
                "REQUIRE_AUTH is false on a deployed instance; API endpoints are "
                "publicly callable. Set REQUIRE_AUTH=true for a non-demo deployment."
            )

    def get_jwt_secret(self) -> str:
        if self.jwt_secret:
            return self.jwt_secret
        if self._ephemeral_jwt_secret is None:
            self._ephemeral_jwt_secret = secrets.token_urlsafe(48)
        return self._ephemeral_jwt_secret
