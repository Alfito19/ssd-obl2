import logging

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import cart, catalog, chat, orders, voice
from app.core.config import get_settings
from app.services.errors import DomainError

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
log = logging.getLogger("app")

app = FastAPI(title="MercaNova API", version="0.1.0")
app.include_router(catalog.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(chat.router)
app.include_router(voice.router)


# Formato de error único para todo el front: {"error", "message", "details"}


@app.exception_handler(DomainError)
async def domain_error_handler(_: Request, exc: DomainError):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": exc.code, "message": exc.message, "details": exc.details},
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    errors = exc.errors()
    first = errors[0] if errors else {}
    message = str(first.get("msg", "Datos inválidos")).removeprefix("Value error, ")
    return JSONResponse(
        status_code=422,
        content={
            "error": "invalid_request",
            "message": message,
            "details": {"errors": jsonable_encoder(errors, custom_encoder={Exception: str})},
        },
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(_: Request, exc: Exception):
    log.exception("Error no controlado: %s", exc)
    return JSONResponse(
        status_code=500,
        content={
            "error": "internal_error",
            "message": "Ocurrió un error inesperado. Probá de nuevo en unos segundos.",
            "details": {},
        },
    )


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "env": settings.app_env}
