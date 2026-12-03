from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
from decimal import Decimal
from typing import Any

from fastapi import Header, HTTPException


def checkout_is_enabled() -> bool:
    return os.getenv("CHECKOUT_ENABLED", "false").lower() == "true" and os.getenv("PAYMENT_PROVIDER", "disabled") != "disabled"


def require_admin(x_shop_admin_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("SHOP_ADMIN_API_KEY", "")
    if not expected or not x_shop_admin_key or not hmac.compare_digest(expected, x_shop_admin_key):
        raise HTTPException(status_code=401, detail="Admin authentication required")


def normalize_sku(value: str) -> str:
    value = value.strip().upper()
    if not re.fullmatch(r"[A-Z0-9][A-Z0-9._-]{1,79}", value):
        raise ValueError("Invalid SKU")
    return value


def money_to_minor(amount: Decimal) -> int:
    if not amount.is_finite() or amount <= 0 or amount.as_tuple().exponent < -2:
        raise ValueError("Invalid monetary amount")
    return int(amount * 100)


def order_number() -> str:
    return "ZSH-" + secrets.token_hex(5).upper()
