import pytest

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
    )
    monkeypatch.setattr(main_module, "get_settings", lambda: settings)

    app = main_module.create_app()

    assert app.title
