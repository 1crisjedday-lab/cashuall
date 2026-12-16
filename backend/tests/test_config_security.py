import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.core.config import Settings


@pytest.mark.parametrize(
    "debug,secret",
    [
        (True, "x" * 40),
        (False, "dev-only-secret-change-in-production-32chars"),
        (False, "CAMBIAR_ESTE_SECRETO_EN_PRODUCCION_32_CHARS_MIN"),
        (False, "corto"),
    ],
)
def test_production_rejects_insecure_settings(monkeypatch, debug, secret):
    settings = Settings(
        APP_ENV="production",
        DEBUG=debug,
        JWT_SECRET_KEY=secret,
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)

    with pytest.raises(RuntimeError):
        main_module.create_app()


def test_production_accepts_safe_settings(monkeypatch):
    settings = Settings(
        APP_ENV="production",
        DEBUG=False,
        JWT_SECRET_KEY="clave-segura-de-produccion-con-40-caracteres",
        SMTP_HOST="smtp.bodega.pe",
        SMTP_FROM_EMAIL="no-reply@bodega.pe",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)

    app = main_module.create_app()

    assert app.title


def test_production_requires_email_provider_config(monkeypatch):
    settings = Settings(
        APP_ENV="production",
        DEBUG=False,
        JWT_SECRET_KEY="clave-segura-de-produccion-con-40-caracteres",
        SMTP_HOST="",
        SMTP_FROM_EMAIL="",
        SMTP_USERNAME="",
        EMAIL_FROM_EMAIL="",
        RESEND_API_KEY="",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)

    with pytest.raises(RuntimeError, match="SMTP"):
        main_module.create_app()


def test_production_accepts_resend_email_config(monkeypatch):
    settings = Settings(
        APP_ENV="production",
        DEBUG=False,
        JWT_SECRET_KEY="clave-segura-de-produccion-con-40-caracteres",
        SMTP_HOST="",
        SMTP_FROM_EMAIL="",
        SMTP_USERNAME="",
        RESEND_API_KEY="re_clave_de_prueba",
        EMAIL_FROM_EMAIL="no-reply@bodega.pe",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)

    app = main_module.create_app()

    assert app.title


@pytest.mark.parametrize(
    ("raw_url", "expected_url"),
    [
        (
            "postgres://user:pass@host:5432/db",
            "postgresql+psycopg://user:pass@host:5432/db",
        ),
        (
            "postgresql://user:pass@host:5432/db",
            "postgresql+psycopg://user:pass@host:5432/db",
        ),
        (
            "postgresql+psycopg://user:pass@host:5432/db",
            "postgresql+psycopg://user:pass@host:5432/db",
        ),
        ("sqlite:///tmp/test.db", "sqlite:///tmp/test.db"),
    ],
)
def test_database_url_normalizes_managed_postgres(raw_url, expected_url):
    assert Settings(DATABASE_URL=raw_url).DATABASE_URL == expected_url


def test_production_cors_only_allows_configured_origins(monkeypatch):
    settings = Settings(
        APP_ENV="production",
        DEBUG=False,
        JWT_SECRET_KEY="clave-segura-de-produccion-con-40-caracteres",
        SMTP_HOST="smtp.bodega.pe",
        SMTP_FROM_EMAIL="no-reply@bodega.pe",
        CORS_ORIGINS="https://app.bodega.pe",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    client = TestClient(main_module.create_app())

    blocked = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:9999",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert blocked.headers.get("access-control-allow-origin") is None

    allowed = client.options(
        "/health",
        headers={
            "Origin": "https://app.bodega.pe",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert (
        allowed.headers.get("access-control-allow-origin")
        == "https://app.bodega.pe"
    )


def test_development_cors_allows_localhost_any_port(monkeypatch):
    settings = Settings(
        APP_ENV="development",
        DEBUG=True,
        CORS_ORIGINS="https://app.bodega.pe",
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)
    client = TestClient(main_module.create_app())

    allowed = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:53123",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert (
        allowed.headers.get("access-control-allow-origin")
        == "http://localhost:53123"
    )
