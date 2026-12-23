from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    LIMIT = "LIMIT"


class OrderStatus(str, Enum):
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"


def validate_strict_int(val: Any, name: str, min_val: int | None = None, allow_zero: bool = True) -> int:
    if not isinstance(val, int) or isinstance(val, bool):
        raise ValueError(f"{name} must be a strict int, got {type(val)}")
    if min_val is not None:
        if allow_zero:
            if val < min_val:
                raise ValueError(f"{name} must be >= {min_val}")
        else:
            if val < min_val:
                raise ValueError(f"{name} must be >= {min_val}")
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
        validate_strict_int(self.cash, "cash", 0)
        validate_strict_int(self.locked_cash, "locked_cash", 0)
        validate_strict_int(self.asset, "asset", 0)
        validate_strict_int(self.locked_asset, "locked_asset", 0)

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
    filled_qty: int = 0
    remaining_qty: int = 0
    status: str = OrderStatus.OPEN.value

    def __post_init__(self):
        validate_strict_int(self.order_id, "order_id", 1, allow_zero=False)
        if not isinstance(self.user_id, str) or not self.user_id:
            raise ValueError("user_id must be a non-empty string")
        if self.side not in (Side.BUY.value, Side.SELL.value):
            raise ValueError(f"Invalid side: {self.side}")
        if self.order_type not in (OrderType.LIMIT.value,):
            raise ValueError(f"Invalid order_type: {self.order_type}")
        validate_strict_int(self.price, "price", 0, allow_zero=False)
        validate_strict_int(self.quantity, "quantity", 0, allow_zero=False)
        validate_strict_int(self.filled_qty, "filled_qty", 0)
        validate_strict_int(self.remaining_qty, "remaining_qty", 0)
        if self.remaining_qty == 0 and self.filled_qty == 0:
            self.remaining_qty = self.quantity
        if self.filled_qty + self.remaining_qty != self.quantity:
            raise ValueError("filled_qty + remaining_qty must equal quantity")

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

    def __post_init__(self):
        validate_strict_int(self.trade_id, "trade_id", 1, allow_zero=False)
        validate_strict_int(self.buy_order_id, "buy_order_id", 1, allow_zero=False)
        validate_strict_int(self.sell_order_id, "sell_order_id", 1, allow_zero=False)
        if not isinstance(self.buyer_id, str) or not self.buyer_id:
            raise ValueError("buyer_id must be non-empty string")
        if not isinstance(self.seller_id, str) or not self.seller_id:
            raise ValueError("seller_id must be non-empty string")
        validate_strict_int(self.price, "price", 0, allow_zero=False)
        validate_strict_int(self.quantity, "quantity", 0, allow_zero=False)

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
