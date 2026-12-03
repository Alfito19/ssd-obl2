"""Modelo de datos (SQLAlchemy 2.0 ORM).

Dos grupos de tablas:
- Catálogo: refleja las hojas del dataset de la cátedra (products, specifications,
  prices, inventory, warehouses, brands, categories, product_relations).
- Operación: estado que genera la aplicación (carts, cart_items, orders, order_items).
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    JSON,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from pgvector.sqlalchemy import Vector
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

Money = Numeric(10, 2)
EMBEDDING_DIMENSIONS = 768


class Base(DeclarativeBase):
    pass


# ---------------------------------------------------------------- Catálogo


class Brand(Base):
    __tablename__ = "brands"

    brand_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    country_of_origin: Mapped[str | None] = mapped_column(String(80))
    positioning: Mapped[str | None] = mapped_column(String(40))


class Category(Base):
    """Cada fila es una subcategoría dentro de una categoría (ej. Monitors > Gaming)."""

    __tablename__ = "categories"

    subcategory_id: Mapped[str] = mapped_column(String(10), primary_key=True)
    subcategory_name: Mapped[str] = mapped_column(String(80))
    category_id: Mapped[str] = mapped_column(String(10), index=True)
    category_name: Mapped[str] = mapped_column(String(80))
    department: Mapped[str | None] = mapped_column(String(80))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)


class Product(Base):
    __tablename__ = "products"

    product_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    sku: Mapped[str] = mapped_column(String(20), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    brand_id: Mapped[str] = mapped_column(ForeignKey("brands.brand_id"))
    category: Mapped[str] = mapped_column(String(80), index=True)
    subcategory: Mapped[str] = mapped_column(String(80))
    short_description: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    # Listas separadas por "; " en el dataset, se guardan tal cual
    recommended_for: Mapped[str | None] = mapped_column(Text)
    not_recommended_for: Mapped[str | None] = mapped_column(Text)
    key_features: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[str | None] = mapped_column(Text)
    color: Mapped[str | None] = mapped_column(String(40))
    weight_kg: Mapped[float | None] = mapped_column(Float)
    width_cm: Mapped[float | None] = mapped_column(Float)
    height_cm: Mapped[float | None] = mapped_column(Float)
    depth_cm: Mapped[float | None] = mapped_column(Float)
    warranty_months: Mapped[int | None] = mapped_column(Integer)
    return_days: Mapped[int | None] = mapped_column(Integer)
    rating: Mapped[float | None] = mapped_column(Float)
    review_count: Mapped[int | None] = mapped_column(Integer)
    launch_date: Mapped[date | None] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    image_url: Mapped[str | None] = mapped_column(String(300))

    brand: Mapped[Brand] = relationship()
    price: Mapped["Price"] = relationship(back_populates="product", uselist=False)
    specifications: Mapped[list["Specification"]] = relationship(back_populates="product")
    inventory: Mapped[list["Inventory"]] = relationship(back_populates="product")


class Specification(Base):
    __tablename__ = "specifications"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), index=True)
    attribute_group: Mapped[str] = mapped_column(String(60))
    attribute_name: Mapped[str] = mapped_column(String(80))
    value_text: Mapped[str | None] = mapped_column(String(200))
    value_number: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(20))

    product: Mapped[Product] = relationship(back_populates="specifications")


class Price(Base):
    __tablename__ = "prices"

    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    list_price: Mapped[Decimal] = mapped_column(Money)
    current_price: Mapped[Decimal] = mapped_column(Money)
    discount_percent: Mapped[float] = mapped_column(Float, default=0)
    tax_included: Mapped[bool] = mapped_column(Boolean, default=True)
    price_updated_at: Mapped[datetime | None] = mapped_column(DateTime)

    product: Mapped[Product] = relationship(back_populates="price")


class Warehouse(Base):
    __tablename__ = "warehouses"

    warehouse_id: Mapped[str] = mapped_column(String(20), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    city: Mapped[str] = mapped_column(String(80))
    department: Mapped[str] = mapped_column(String(80))
    country: Mapped[str] = mapped_column(String(80))
    pickup_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    shipping_enabled: Mapped[bool] = mapped_column(Boolean, default=True)


class Inventory(Base):
    """Stock de un producto en un depósito. available = on_hand - reserved."""

    __tablename__ = "inventory"

    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), primary_key=True)
    warehouse_id: Mapped[str] = mapped_column(
        ForeignKey("warehouses.warehouse_id"), primary_key=True
    )
    on_hand_qty: Mapped[int] = mapped_column(Integer)
    reserved_qty: Mapped[int] = mapped_column(Integer, default=0)
    available_qty: Mapped[int] = mapped_column(Integer)
    inventory_status: Mapped[str] = mapped_column(String(20))
    inventory_updated_at: Mapped[datetime | None] = mapped_column(DateTime)

    product: Mapped[Product] = relationship(back_populates="inventory")
    warehouse: Mapped[Warehouse] = relationship()


class ProductRelation(Base):
    """alternative_to | accessory_for | often_bought_with"""

    __tablename__ = "product_relations"

    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), primary_key=True)
    related_product_id: Mapped[str] = mapped_column(
        ForeignKey("products.product_id"), primary_key=True
    )
    relation_type: Mapped[str] = mapped_column(String(30), primary_key=True)
    strength: Mapped[float] = mapped_column(Float)


class ProductEmbedding(Base):
    """Vector semántico de cada producto (pgvector). Se regenera solo si cambia el texto."""

    __tablename__ = "product_embeddings"

    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    model: Mapped[str] = mapped_column(String(60))
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBEDDING_DIMENSIONS))


# --------------------------------------------------------------- Operación


class Cart(Base):
    """Un carrito por sesión anónima (no hay autenticación, fuera de alcance)."""

    __tablename__ = "carts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )

    items: Mapped[list["CartItem"]] = relationship(
        back_populates="cart", cascade="all, delete-orphan", order_by="CartItem.id"
    )


class CartItem(Base):
    __tablename__ = "cart_items"
    __table_args__ = (UniqueConstraint("cart_id", "product_id"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    cart_id: Mapped[int] = mapped_column(ForeignKey("carts.id", ondelete="CASCADE"))
    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"))
    quantity: Mapped[int] = mapped_column(Integer)

    cart: Mapped[Cart] = relationship(back_populates="items")
    product: Mapped[Product] = relationship()


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_number: Mapped[str] = mapped_column(String(20), unique=True)  # MN-ORD-000001
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    # Evita órdenes duplicadas si el usuario hace doble clic en "Confirmar"
    idempotency_key: Mapped[str] = mapped_column(String(64), unique=True)
    status: Mapped[str] = mapped_column(String(20), default="confirmed")

    customer_name: Mapped[str] = mapped_column(String(120))
    customer_email: Mapped[str] = mapped_column(String(120))
    customer_phone: Mapped[str | None] = mapped_column(String(40))
    delivery_method: Mapped[str] = mapped_column(String(20))  # shipping | pickup
    shipping_address: Mapped[str | None] = mapped_column(String(200))
    shipping_city: Mapped[str | None] = mapped_column(String(80))
    pickup_warehouse_id: Mapped[str | None] = mapped_column(
        ForeignKey("warehouses.warehouse_id")
    )
    payment_method: Mapped[str] = mapped_column(String(30))  # simulado, nunca datos reales

    currency: Mapped[str] = mapped_column(String(3), default="USD")
    subtotal: Mapped[Decimal] = mapped_column(Money)
    shipping_cost: Mapped[Decimal] = mapped_column(Money, default=0)
    total: Mapped[Decimal] = mapped_column(Money)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan"
    )


class ChatMessage(Base):
    """Historial de la conversación con el asistente (state de la sesión)."""

    __tablename__ = "chat_messages"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    role: Mapped[str] = mapped_column(String(12))  # user | assistant
    content: Mapped[str] = mapped_column(Text)
    # Respuesta estructurada del asistente: product_ids, display, suggested_replies...
    payload: Mapped[dict | None] = mapped_column(JSON)
    is_error: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class AgentTrace(Base):
    """Observabilidad: qué hizo el agente en cada turno (tools, argumentos, tiempos,
    guardrails activados). Permite reconstruir por qué respondió lo que respondió."""

    __tablename__ = "agent_traces"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    user_message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20))  # ok | max_steps | llm_error | error
    steps: Mapped[list] = mapped_column(JSON)
    llm_calls: Mapped[int] = mapped_column(Integer, default=0)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class OrderItem(Base):
    """Guarda una 'foto' del nombre y precio al momento de comprar:
    si el precio cambia después, la orden histórica no se altera."""

    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id", ondelete="CASCADE"))
    product_id: Mapped[str] = mapped_column(ForeignKey("products.product_id"))
    product_name: Mapped[str] = mapped_column(String(200))
    unit_price: Mapped[Decimal] = mapped_column(Money)
    quantity: Mapped[int] = mapped_column(Integer)
    line_total: Mapped[Decimal] = mapped_column(Money)

    order: Mapped[Order] = relationship(back_populates="items")
