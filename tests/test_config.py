import pytest

from app.config import Settings


def test_from_env_rejects_placeholder_jwt_secret(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET", "replace-with-a-random-secret-at-least-32-characters"
    )
    with pytest.raises(RuntimeError, match="placeholder or short JWT_SECRET"):
        Settings.from_env()


def test_from_env_rejects_short_jwt_secret(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "too-short")
    with pytest.raises(RuntimeError, match="at least 32 characters"):
        Settings.from_env()


def test_from_env_without_secret_uses_ephemeral_secret(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    monkeypatch.delenv("APP_JWT_SECRET", raising=False)
    settings = Settings.from_env()
    assert settings.jwt_secret is None
    assert len(settings.get_jwt_secret()) >= 32


def test_from_env_defaults_cors_to_render_origin(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "x" * 48)
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://demo.example.com")
    settings = Settings.from_env()
    assert settings.cors_origins == ("https://demo.example.com",)
