from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any

def validate_int(val: Any, name: str, min_val: int | None = None, allow_zero: bool = True) -> int:
    if not isinstance(val, int) or isinstance(val, bool):
        raise ValueError(f"{name} must be a strict int, got {type(val)}")
    if min_val is not None:
        if allow_zero and val < min_val:
            raise ValueError(f"{name} must be >= {min_val}, got {val}")
        elif not allow_zero and val <= min_val:
            raise ValueError(f"{name} must be > {min_val}, got {val}")
    return val

@dataclass
class Account:
    user_id: str
    cash: int = 0
    locked_cash: int = 0
    asset: int = 0
    locked_asset: int = 0

    def __post_init__(self):
        if not isinstance(self.user_id, str) or not self.user_id:
            raise ValueError("user_id must be a non-empty string")
        validate_int(self.cash, "cash", 0)
        validate_int(self.locked_cash, "locked_cash", 0)
        validate_int(self.asset, "asset", 0)
        validate_int(self.locked_asset, "locked_asset", 0)

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "cash": self.cash,
            "locked_cash": self.locked_cash,
            "asset": self.asset,
            "locked_asset": self.locked_asset,
        }

@dataclass
class Order:
    order_id: int
    user_id: str
    side: str
    order_type: str
    price: int
    quantity: int
    filled_qty: int
    remaining_qty: int
    status: str

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "user_id": self.user_id,
            "side": self.side,
            "order_type": self.order_type,
            "price": self.price,
            "quantity": self.quantity,
            "filled_qty": self.filled_qty,
            "remaining_qty": self.remaining_qty,
            "status": self.status,
        }

@dataclass
class Trade:
    trade_id: int
    buy_order_id: int
    sell_order_id: int
    buyer_id: str
    seller_id: str
    price: int
    quantity: int

    def to_dict(self) -> dict:
        return {
            "trade_id": self.trade_id,
            "buy_order_id": self.buy_order_id,
            "sell_order_id": self.sell_order_id,
            "buyer_id": self.buyer_id,
            "seller_id": self.seller_id,
            "price": self.price,
            "quantity": self.quantity,
        }
