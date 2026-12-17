from fastapi import FastAPI, HTTPException
from sqlalchemy import text

from app.core.database import engine
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging_config import setup_logging


def _validate_production_settings(settings: Settings) -> None:
    if settings.APP_ENV != "production":
        return
    insecure_secrets = {
        "dev-only-secret-change-in-production-32chars",
        "CAMBIAR_ESTE_SECRETO_EN_PRODUCCION_32_CHARS_MIN",
    }
    if settings.DEBUG:
        raise RuntimeError("DEBUG debe estar desactivado en producción.")
    if (
        settings.JWT_SECRET_KEY in insecure_secrets
        or len(settings.JWT_SECRET_KEY) < 32
    ):
        raise RuntimeError(
            "Configura un JWT_SECRET_KEY seguro (mínimo 32 caracteres) en producción."
        )
    if not settings.email_enabled:
        raise RuntimeError(
            "Configura el envío de correos en producción: SMTP_HOST y "
            "SMTP_FROM_EMAIL/SMTP_USERNAME, o RESEND_API_KEY y EMAIL_FROM_EMAIL."
        )


def create_app() -> FastAPI:
    settings = get_settings()
    _validate_production_settings(settings)
    setup_logging(debug=settings.DEBUG)

    app = FastAPI(
        title=settings.APP_NAME,
        version="1.0.0",
        description="API REST para la gestión inteligente de inventarios con IA y ML.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_origin_regex=(
            None
            if settings.APP_ENV == "production"
            else r"^https?://(localhost|127\.0\.0\.1|10\.0\.2\.2)(:\d+)?$"
        ),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @app.get("/health", tags=["Sistema"])
    def health():
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except Exception:
            raise HTTPException(
                status_code=503,
                detail="Base de datos no disponible",
            ) from None

        return {
            "status": "ok",
            "app": settings.APP_NAME,
            "database": "connected",
            "gemini_configured": settings.gemini_enabled,
        }

    return app


app = create_app()

