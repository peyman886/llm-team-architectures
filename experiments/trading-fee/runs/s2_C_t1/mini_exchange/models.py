"""Data types for the mini_exchange package."""

from enum import Enum


class Side(Enum):
    """Enumeration of order sides."""
    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    """Enumeration of order types. Supports LIMIT, IOC (Immediate-or-Cancel), and FOK (Fill-or-Kill)."""
    LIMIT = "LIMIT"
    IOC = "IOC"
    FOK = "FOK"


class OrderStatus(Enum):
    """Enumeration of order statuses. EXPIRED is used for IOC orders with unfilled remainder and FOK orders that could not be fully filled."""
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    EXPIRED = "EXPIRED"


class Order:
    """Data class representing a single order.

    All numeric fields are strict int. filled_qty and remaining_qty are
    mutated by exchange.py during settlement. status is mutated by
    exchange.py during lifecycle transitions.
    """

    def __init__(
        self,
        order_id: int,
        user_id: str,
        side: Side,
        order_type: OrderType,
        price: int,
        quantity: int,
        filled_qty: int = 0,
        remaining_qty: int = None,
        status: OrderStatus = OrderStatus.OPEN,
    ):
        self.order_id = order_id
        self.user_id = user_id
        self.side = side
        self.order_type = order_type
        self.price = price
        self.quantity = quantity
        self.filled_qty = filled_qty
        self.remaining_qty = remaining_qty if remaining_qty is not None else quantity
        self.status = status

    def to_dict(self) -> dict:
        """Returns a JSON-serializable dict with keys order_id, user_id,
        side (str value), order_type (str value), price, quantity,
        filled_qty, remaining_qty, status (str value)."""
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
    """Data class representing a single executed trade.

    Immutable after creation.
    """

    def __init__(
        self,
        trade_id: int,
        buy_order_id: int,
        sell_order_id: int,
        buyer_id: str,
        seller_id: str,
        price: int,
        quantity: int,
    ):
        self.trade_id = trade_id
        self.buy_order_id = buy_order_id
        self.sell_order_id = sell_order_id
        self.buyer_id = buyer_id
        self.seller_id = seller_id
        self.price = price
        self.quantity = quantity

    def to_dict(self) -> dict:
        """Returns a JSON-serializable dict with keys trade_id,
        buy_order_id, sell_order_id, buyer_id, seller_id, price, quantity."""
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
    """Data class representing a user account.

    All numeric fields are strict int. locked_cash and locked_asset start
    at 0. Mutated by exchange.py during locking, settlement, and cancellation.
    """

    def __init__(
        self,
        user_id: str,
        cash: int,
        asset: int,
        locked_cash: int = 0,
        locked_asset: int = 0,
    ):
        self.user_id = user_id
        self.cash = cash
        self.locked_cash = locked_cash
        self.asset = asset
        self.locked_asset = locked_asset

    def to_dict(self) -> dict:
        """Returns a JSON-serializable dict with keys user_id, cash,
        locked_cash, asset, locked_asset."""
        return {
            "user_id": self.user_id,
            "cash": self.cash,
            "locked_cash": self.locked_cash,
            "asset": self.asset,
            "locked_asset": self.locked_asset,
        }
