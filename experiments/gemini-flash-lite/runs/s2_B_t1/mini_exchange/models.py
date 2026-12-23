from dataclasses import dataclass, field
from enum import Enum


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

def validate_int(val, min_val=0, allow_zero=True):
    if not isinstance(val, int) or isinstance(val, bool):
        raise ValueError(f"Expected strict int, got {type(val)}")
    if allow_zero:
        if val < min_val:
            raise ValueError(f"Value {val} must be >= {min_val}")
    else:
        if val <= 0 and min_val == 0:
            raise ValueError(f"Value {val} must be > 0")
        if val < min_val:
            raise ValueError(f"Value {val} must be > {min_val}")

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
        validate_int(self.cash, 0)
        validate_int(self.locked_cash, 0)
        validate_int(self.asset, 0)
        validate_int(self.locked_asset, 0)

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
    remaining_qty: int = field(init=False)
    status: str = OrderStatus.OPEN.value

    def __post_init__(self):
        validate_int(self.order_id, 1, allow_zero=False)
        if not isinstance(self.user_id, str) or not self.user_id:
            raise ValueError("user_id must be a non-empty string")
        if self.side not in {Side.BUY.value, Side.SELL.value}:
            raise ValueError(f"Invalid side: {self.side}")
        if self.order_type not in {OrderType.LIMIT.value, OrderType.IOC.value, OrderType.FOK.value}:
            raise ValueError(f"Invalid order_type: {self.order_type}")
        validate_int(self.price, 0, allow_zero=False)
        validate_int(self.quantity, 0, allow_zero=False)
        validate_int(self.filled_qty, 0)
        self.remaining_qty = self.quantity - self.filled_qty
        if self.remaining_qty < 0:
            raise ValueError("filled_qty cannot exceed quantity")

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
        validate_int(self.trade_id, 1, allow_zero=False)
        validate_int(self.buy_order_id, 1, allow_zero=False)
        validate_int(self.sell_order_id, 1, allow_zero=False)
        if not isinstance(self.buyer_id, str) or not self.buyer_id:
            raise ValueError("buyer_id must be non-empty string")
        if not isinstance(self.seller_id, str) or not self.seller_id:
            raise ValueError("seller_id must be non-empty string")
        validate_int(self.price, 0, allow_zero=False)
        validate_int(self.quantity, 0, allow_zero=False)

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
