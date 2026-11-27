from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppException(Exception):
    """Excepción base de dominio con código HTTP y mensaje en español."""

    def __init__(self, message: str, status_code: int = 400, code: str = "app_error"):
        self.message = message
        self.status_code = status_code
        self.code = code
        super().__init__(message)


class NotFoundError(AppException):
    def __init__(self, message: str = "Recurso no encontrado."):
        super().__init__(message=message, status_code=404, code="not_found")


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Credenciales inválidas o sesión expirada."):
        super().__init__(message=message, status_code=401, code="unauthorized")


class ForbiddenError(AppException):
    def __init__(self, message: str = "No tienes permisos para realizar esta acción."):
        super().__init__(message=message, status_code=403, code="forbidden")


class ConflictError(AppException):
    def __init__(self, message: str = "Conflicto con el estado actual del recurso."):
        super().__init__(message=message, status_code=409, code="conflict")


class InsufficientStockError(AppException):
    def __init__(self, message: str = "Stock insuficiente para completar la operación."):
        super().__init__(message=message, status_code=400, code="insufficient_stock")


class ValidationDomainError(AppException):
    def __init__(self, message: str = "Los datos proporcionados no son válidos."):
        super().__init__(message=message, status_code=422, code="validation_error")


def register_exception_handlers(app: FastAPI) -> None:
    """Registra manejadores globales de excepciones para respuestas uniformes."""

    @app.exception_handler(AppException)
    async def handle_app_exception(_request: Request, exc: AppException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_exception(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "loc": ".".join(str(x) for x in err.get("loc", [])),
                "msg": err.get("msg", "Valor inválido"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=422,
            content={
                "detail": "Error de validación en los datos enviados.",
                "code": "request_validation_error",
                "errors": errors,
            },
        )

