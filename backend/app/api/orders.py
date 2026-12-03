from fastapi import APIRouter, Depends, Header
from sqlalchemy.orm import Session

from app.api.deps import get_session_id
from app.db.session import get_db
from app.schemas import CheckoutRequest, CheckoutSummary, DeliveryMethod, OrderOut
from app.services import checkout, orders

router = APIRouter(prefix="/api", tags=["checkout y órdenes"])


@router.get("/checkout/summary", response_model=CheckoutSummary)
def summary(
    delivery_method: DeliveryMethod = "shipping",
    pickup_warehouse_id: str | None = None,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
):
    return checkout.get_summary(db, session_id, delivery_method, pickup_warehouse_id)


@router.post("/orders", response_model=OrderOut, status_code=201)
def place_order(
    body: CheckoutRequest,
    idempotency_key: str = Header(..., alias="Idempotency-Key", min_length=8, max_length=64),
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
):
    """Registra la compra. Solo la invoca la UI tras la confirmación explícita del usuario
    (RF-12): el asistente de IA no tiene una tool para esto."""
    return checkout.place_order(db, session_id, body, idempotency_key)


@router.get("/orders", response_model=list[OrderOut])
def list_orders(session_id: str = Depends(get_session_id), db: Session = Depends(get_db)):
    return orders.list_orders(db, session_id)


@router.get("/orders/{order_number}", response_model=OrderOut)
def get_order(
    order_number: str, session_id: str = Depends(get_session_id), db: Session = Depends(get_db)
):
    return orders.get_order(db, session_id, order_number)
