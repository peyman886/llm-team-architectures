from dataclasses import dataclass, asdict
from enum import Enum

def validate_strict_int(val, name: str, min_val: int = 0):
    if not isinstance(val, int) or isinstance(val, bool):
        raise ValueError(f"{name} must be a strict int, got {type(val)}")
    if val < min_val:
        raise ValueError(f"{name} must be >= {min_val}, got {val}")

class Side(str, Enum):
    BUY = "BUY"
    SELL = "SELL"

class OrderType(str, Enum):
    LIMIT = "LIMIT"
    IOC = "IOC"
    FOK = "FOK"

class OrderStatus(str, Enum):
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    EXPIRED = "EXPIRED"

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
        validate_strict_int(self.order_id, "order_id", 1)
        if not isinstance(self.user_id, str) or not self.user_id:
            raise ValueError("user_id must be a non-empty string")
        if self.side not in (Side.BUY.value, Side.SELL.value):
            raise ValueError(f"Invalid side: {self.side}")
        if self.order_type not in (OrderType.LIMIT.value, OrderType.IOC.value, OrderType.FOK.value):
            raise ValueError(f"Invalid order_type: {self.order_type}")
        validate_strict_int(self.price, "price", 1)
        validate_strict_int(self.quantity, "quantity", 1)
        validate_strict_int(self.filled_qty, "filled_qty", 0)
        validate_strict_int(self.remaining_qty, "remaining_qty", 0)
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
        validate_strict_int(self.trade_id, "trade_id", 1)
        validate_strict_int(self.buy_order_id, "buy_order_id", 1)
        validate_strict_int(self.sell_order_id, "sell_order_id", 1)
        if not isinstance(self.buyer_id, str) or not self.buyer_id:
            raise ValueError("buyer_id must be a non-empty string")
        if not isinstance(self.seller_id, str) or not self.seller_id:
            raise ValueError("seller_id must be a non-empty string")
        validate_strict_int(self.price, "price", 1)
        validate_strict_int(self.quantity, "quantity", 1)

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
