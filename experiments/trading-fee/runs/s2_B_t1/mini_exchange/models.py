from enum import Enum


class Side(Enum):
    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    LIMIT = "LIMIT"
    IOC = "IOC"
    FOK = "FOK"


class OrderStatus(Enum):
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    EXPIRED = "EXPIRED"


class Order:
    __slots__ = ("order_id", "user_id", "side", "order_type", "price",
                 "quantity", "filled_qty", "remaining_qty", "status")

    def __init__(self, order_id: int, user_id: str, side: Side,
                 order_type: OrderType, price: int, quantity: int):
        self.order_id = order_id
        self.user_id = user_id
        self.side = side
        self.order_type = order_type
        self.price = price
        self.quantity = quantity
        self.filled_qty = 0
        self.remaining_qty = quantity
        self.status = OrderStatus.OPEN

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id,
            "user_id": self.user_id,
            "side": self.side.value,
            "order_type": self.order_type.value,
            "price": self.price,
            "quantity": self.quantity,
            "filled_qty": self.filled_qty,
            "remaining_qty": self.remaining_qty,
            "status": self.status.value,
        }


class Trade:
    __slots__ = ("trade_id", "buy_order_id", "sell_order_id",
                 "buyer_id", "seller_id", "price", "quantity")

    def __init__(self, trade_id: int, buy_order_id: int, sell_order_id: int,
                 buyer_id: str, seller_id: str, price: int, quantity: int):
        self.trade_id = trade_id
        self.buy_order_id = buy_order_id
        self.sell_order_id = sell_order_id
        self.buyer_id = buyer_id
        self.seller_id = seller_id
        self.price = price
        self.quantity = quantity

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


class Account:
    __slots__ = ("user_id", "cash", "locked_cash", "asset", "locked_asset")

    def __init__(self, user_id: str, cash: int = 0, asset: int = 0):
        self.user_id = user_id
        self.cash = cash
        self.locked_cash = 0
        self.asset = asset
        self.locked_asset = 0

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "cash": self.cash,
            "locked_cash": self.locked_cash,
            "asset": self.asset,
            "locked_asset": self.locked_asset,
        }
