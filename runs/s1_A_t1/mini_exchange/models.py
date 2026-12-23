from enum import Enum
from dataclasses import dataclass, field


class Side(Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    LIMIT = "LIMIT"


class OrderStatus(Enum):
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


@dataclass
class Order:
    order_id: int
    user_id: str
    side: Side
    order_type: OrderType
    price: int
    quantity: int
    filled_qty: int = 0
    remaining_qty: int = 0
    status: OrderStatus = OrderStatus.OPEN

    def __post_init__(self):
        if self.remaining_qty == 0 and self.filled_qty == 0:
            self.remaining_qty = self.quantity


@dataclass
class Trade:
    trade_id: int
    buy_order_id: int
    sell_order_id: int
    buyer_id: str
    seller_id: str
    price: int
    quantity: int
