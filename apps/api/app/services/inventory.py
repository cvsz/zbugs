from sqlalchemy import update
from sqlalchemy.orm import Session

from app.models import Inventory


class InsufficientInventory(Exception):
    """Raised when neither on-hand stock nor configured preorder capacity is available."""


def reserve_inventory(
    session: Session,
    product_variant_id: str,
    quantity: int,
    *,
    allow_preorder: bool = False,
) -> str:
    """Atomically reserve stock; the caller owns the surrounding transaction.

    Returns "stock" or "preorder". A conditional UPDATE prevents concurrent
    requests from reserving more units than the configured capacity.
    """
    if quantity <= 0:
        raise ValueError("quantity must be positive")

    stock_result = session.execute(
        update(Inventory)
        .where(
            Inventory.product_variant_id == product_variant_id,
            Inventory.on_hand - Inventory.reserved >= quantity,
        )
        .values(reserved=Inventory.reserved + quantity)
    )
    if stock_result.rowcount == 1:
        return "stock"

    if allow_preorder:
        preorder_result = session.execute(
            update(Inventory)
            .where(
                Inventory.product_variant_id == product_variant_id,
                Inventory.preorder_limit - Inventory.preorder_allocated >= quantity,
            )
            .values(preorder_allocated=Inventory.preorder_allocated + quantity)
        )
        if preorder_result.rowcount == 1:
            return "preorder"

    raise InsufficientInventory("requested quantity is not available")
