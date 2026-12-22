from enum import Enum
from dataclasses import dataclass, field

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

def validate_strict_int(val, name="value", allow_zero=True, positive_only=False, allow_negative=False):
    if not isinstance(val, int) or isinstance(val, bool):
        raise ValueError(f"{name} must be a strict int, got {type(val)}")
    if not allow_negative and val < 0:
        raise ValueError(f"{name} must be >= 0, got {val}")
    if positive_only and val <= 0:
        raise ValueError(f"{name} must be > 0, got {val}")
    if not allow_zero and val == 0:
        raise ValueError(f"{name} must be non-zero, got {val}")

@dataclass
class Account:
    user_id: str
    cash: int = 0
    locked_cash: int = 0
    asset: int = 0
    locked_asset: int = 0

    def to_dict(self):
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
    remaining_qty: int = field(init=False)
    status: str = OrderStatus.OPEN.value

    def __post_init__(self):
        self.remaining_qty = self.quantity - self.filled_qty

    def to_dict(self):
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

    def to_dict(self):
        return {
            "trade_id": self.trade_id,
            "buy_order_id": self.buy_order_id,
            "sell_order_id": self.sell_order_id,
            "buyer_id": self.buyer_id,
            "seller_id": self.seller_id,
            "price": self.price,
            "quantity": self.quantity,
        }
