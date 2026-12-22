from enum import Enum
from dataclasses import dataclass, field
from typing import Dict, Any

def validate_strict_int(value: Any, name: str) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValueError(f"{name} must be a strict int, got {type(value)}")
    return value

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
        validate_strict_int(self.cash, "cash")
        validate_strict_int(self.locked_cash, "locked_cash")
        validate_strict_int(self.asset, "asset")
        validate_strict_int(self.locked_asset, "locked_asset")
        if self.cash < 0 or self.locked_cash < 0 or self.asset < 0 or self.locked_asset < 0:
            raise ValueError("Account balances cannot be negative")

    def to_dict(self) -> Dict[str, Any]:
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
    status: str = OrderStatus.OPEN

    def __post_init__(self):
        validate_strict_int(self.order_id, "order_id")
        if not isinstance(self.user_id, str) or not self.user_id:
            raise ValueError("user_id must be a non-empty string")
        if self.side not in {Side.BUY, Side.SELL}:
            raise ValueError(f"Invalid side: {self.side}")
        if self.order_type not in {OrderType.LIMIT}:
            raise ValueError(f"Invalid order_type: {self.order_type}")
        validate_strict_int(self.price, "price")
        validate_strict_int(self.quantity, "quantity")
        validate_strict_int(self.filled_qty, "filled_qty")
        validate_strict_int(self.remaining_qty, "remaining_qty")

        if self.price <= 0:
            raise ValueError("price must be > 0")
        if self.quantity <= 0:
            raise ValueError("quantity must be > 0")
        if self.filled_qty < 0:
            raise ValueError("filled_qty must be >= 0")
        if self.remaining_qty < 0:
            raise ValueError("remaining_qty must be >= 0")
        if self.filled_qty + self.remaining_qty != self.quantity:
            raise ValueError("filled_qty + remaining_qty must equal quantity")

    def to_dict(self) -> Dict[str, Any]:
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
        validate_strict_int(self.trade_id, "trade_id")
        validate_strict_int(self.buy_order_id, "buy_order_id")
        validate_strict_int(self.sell_order_id, "sell_order_id")
        if not isinstance(self.buyer_id, str) or not self.buyer_id:
            raise ValueError("buyer_id must be a non-empty string")
        if not isinstance(self.seller_id, str) or not self.seller_id:
            raise ValueError("seller_id must be a non-empty string")
        validate_strict_int(self.price, "price")
        validate_strict_int(self.quantity, "quantity")

        if self.trade_id <= 0:
            raise ValueError("trade_id must be > 0")
        if self.buy_order_id <= 0:
            raise ValueError("buy_order_id must be > 0")
        if self.sell_order_id <= 0:
            raise ValueError("sell_order_id must be > 0")
        if self.price <= 0:
            raise ValueError("price must be > 0")
        if self.quantity <= 0:
            raise ValueError("quantity must be > 0")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "trade_id": self.trade_id,
            "buy_order_id": self.buy_order_id,
            "sell_order_id": self.sell_order_id,
            "buyer_id": self.buyer_id,
            "seller_id": self.seller_id,
            "price": self.price,
            "quantity": self.quantity,
        }
