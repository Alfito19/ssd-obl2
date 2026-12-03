"""Errores de dominio. Los services los lanzan con un mensaje pensado para el usuario
(en español); la API los traduce a HTTP y el agente se los pasa al LLM como resultado
de la tool, para que pueda explicarle al usuario qué pasó."""

from typing import Any


class DomainError(Exception):
    status_code = 400
    code = "domain_error"

    def __init__(self, message: str, **details: Any):
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(DomainError):
    status_code = 404
    code = "not_found"


class ProductUnavailableError(DomainError):
    """Producto inactivo o sin stock en ningún depósito."""

    status_code = 409
    code = "product_unavailable"


class InsufficientStockError(DomainError):
    status_code = 409
    code = "insufficient_stock"


class EmptyCartError(DomainError):
    status_code = 409
    code = "empty_cart"


class InvalidRequestError(DomainError):
    status_code = 422
    code = "invalid_request"
