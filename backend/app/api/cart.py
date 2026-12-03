from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_session_id
from app.db.session import get_db
from app.schemas import AddToCartRequest, CartOut, UpdateCartItemRequest
from app.services import cart

router = APIRouter(prefix="/api/cart", tags=["carrito"])


@router.get("", response_model=CartOut)
def get_cart(session_id: str = Depends(get_session_id), db: Session = Depends(get_db)):
    return cart.get_cart(db, session_id)


@router.post("/items", response_model=CartOut)
def add_item(
    body: AddToCartRequest,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
):
    return cart.add_item(db, session_id, body.product_id, body.quantity)


@router.patch("/items/{product_id}", response_model=CartOut)
def update_item(
    product_id: str,
    body: UpdateCartItemRequest,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
):
    return cart.set_item_quantity(db, session_id, product_id, body.quantity)


@router.delete("/items/{product_id}", response_model=CartOut)
def remove_item(
    product_id: str, session_id: str = Depends(get_session_id), db: Session = Depends(get_db)
):
    return cart.remove_item(db, session_id, product_id)


@router.delete("", response_model=CartOut)
def clear(session_id: str = Depends(get_session_id), db: Session = Depends(get_db)):
    return cart.clear_cart(db, session_id)
