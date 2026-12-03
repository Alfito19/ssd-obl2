"""Schemas Pydantic: contratos de la API y también lo que devuelven las tools del agente.
Están separados de los modelos ORM para no exponer la estructura interna de la base."""

import re
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# ----------------------------------------------------------------- Catálogo


class ProductSummary(BaseModel):
    product_id: str
    sku: str
    name: str
    brand: str
    category: str
    subcategory: str
    short_description: str
    price: float
    list_price: float
    discount_percent: float
    currency: str
    rating: float | None
    review_count: int | None
    available_qty: int
    stock_status: str
    image_url: str | None
    active: bool


class SpecOut(BaseModel):
    group: str
    name: str
    value: str


class WarehouseStock(BaseModel):
    warehouse_id: str
    name: str
    city: str
    available_qty: int
    pickup_enabled: bool


class RelatedProduct(BaseModel):
    relation_type: str
    product: ProductSummary


class ProductDetail(ProductSummary):
    description: str
    recommended_for: list[str]
    not_recommended_for: list[str]
    key_features: list[str]
    tags: list[str]
    color: str | None
    warranty_months: int | None
    return_days: int | None
    weight_kg: float | None
    dimensions_cm: str | None
    launch_date: date | None
    specifications: list[SpecOut]
    stock_by_warehouse: list[WarehouseStock]
    related: list[RelatedProduct]


class ProductPage(BaseModel):
    items: list[ProductSummary]
    total: int
    page: int
    page_size: int


class SearchHit(BaseModel):
    product: ProductSummary
    score: float  # puntaje combinado (RRF)
    similarity: float | None  # similitud coseno con la consulta (None si no vino por semántica)
    matched_by: list[str]  # "semantic" y/o "keyword"


class SearchResult(BaseModel):
    query: str
    mode: Literal["hybrid", "keyword"]  # keyword = fallback sin embeddings
    items: list[SearchHit]


class CategoryOut(BaseModel):
    category: str
    subcategories: list[str]
    product_count: int


class ComparisonRow(BaseModel):
    attribute: str
    group: str
    values: list[str | None]  # un valor por producto, en el mismo orden


class ComparisonOut(BaseModel):
    products: list[ProductSummary]
    rows: list[ComparisonRow]


class WarehouseOut(BaseModel):
    warehouse_id: str
    name: str
    city: str
    department: str
    pickup_enabled: bool


# ------------------------------------------------------------------ Carrito


class CartLine(BaseModel):
    product: ProductSummary
    quantity: int
    line_total: float
    issue: str | None = None  # ej. el stock bajó después de agregarlo


class CartOut(BaseModel):
    items: list[CartLine]
    item_count: int
    subtotal: float
    currency: str = "USD"
    has_issues: bool = False


class AddToCartRequest(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1, le=99)


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=99)  # 0 = quitar


# ----------------------------------------------------------------- Checkout

DeliveryMethod = Literal["shipping", "pickup"]
PaymentMethod = Literal["simulated_card", "cash_on_delivery"]


class CheckoutRequest(BaseModel):
    customer_name: str = Field(min_length=2, max_length=120)
    customer_email: str = Field(max_length=120)
    customer_phone: str | None = Field(default=None, max_length=40)
    delivery_method: DeliveryMethod
    shipping_address: str | None = Field(default=None, max_length=200)
    shipping_city: str | None = Field(default=None, max_length=80)
    pickup_warehouse_id: str | None = None
    payment_method: PaymentMethod = "simulated_card"

    @field_validator("customer_email")
    @classmethod
    def _email(cls, v: str) -> str:
        if not EMAIL_RE.match(v.strip()):
            raise ValueError("Email inválido")
        return v.strip().lower()

    @model_validator(mode="after")
    def _delivery(self) -> "CheckoutRequest":
        if self.delivery_method == "shipping" and not (
            self.shipping_address and self.shipping_city
        ):
            raise ValueError("Para envío a domicilio se necesita dirección y ciudad")
        if self.delivery_method == "pickup" and not self.pickup_warehouse_id:
            raise ValueError("Para retiro en tienda se necesita elegir un local")
        return self


class CheckoutSummary(BaseModel):
    cart: CartOut
    delivery_method: DeliveryMethod
    shipping_cost: float
    total: float
    currency: str = "USD"
    can_checkout: bool
    issues: list[str]


# --------------------------------------------------------------- Asistente

Display = Literal["none", "products", "comparison"]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)


class AssistantReply(BaseModel):
    """Respuesta estructurada del asistente. Los productos se cargan de la base al
    momento de responder: precio y stock que ve el usuario nunca salen del texto del LLM."""

    message_id: int
    role: Literal["assistant", "user"] = "assistant"
    message: str
    display: Display = "none"
    products: list[ProductSummary] = []
    comparison: ComparisonOut | None = None
    needs_clarification: bool = False
    suggested_replies: list[str] = []
    suggest_checkout: bool = False
    cart: CartOut | None = None
    cart_changed: bool = False
    is_error: bool = False
    trace_id: int | None = None
    created_at: datetime | None = None


class TraceOut(BaseModel):
    id: int
    user_message: str
    status: str
    steps: list[dict]
    llm_calls: int
    input_tokens: int
    output_tokens: int
    latency_ms: int
    created_at: datetime


class OrderItemOut(BaseModel):
    product_id: str
    product_name: str
    unit_price: float
    quantity: int
    line_total: float
    image_url: str | None = None
    category: str | None = None


class OrderOut(BaseModel):
    order_number: str
    status: str
    created_at: datetime
    customer_name: str
    customer_email: str
    delivery_method: str
    shipping_address: str | None
    shipping_city: str | None
    pickup_warehouse: str | None
    payment_method: str
    items: list[OrderItemOut]
    subtotal: float
    shipping_cost: float
    total: float
    currency: str
