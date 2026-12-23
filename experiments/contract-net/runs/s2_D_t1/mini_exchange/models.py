"""Data models for the mini_exchange package."""

from enum import Enum


class Side(Enum):
    """Order side."""
    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    """Order type."""
    LIMIT = "LIMIT"
    IOC = "IOC"
    FOK = "FOK"


class OrderStatus(Enum):
    """Order status."""
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    EXPIRED = "EXPIRED"


class Order:
    """Represents a single order in the exchange."""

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
        """Return a JSON-serializable dict representation of this order."""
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
    """Represents a single executed trade."""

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
        """Return a JSON-serializable dict representation of this trade."""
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
    """Represents a user account with cash and asset balances."""

    def __init__(
        self,
        user_id: str,
        cash: int = 0,
        asset: int = 0,
    ):
        self.user_id = user_id
        self.cash = cash
        self.locked_cash = 0
        self.asset = asset
        self.locked_asset = 0

    def to_dict(self) -> dict:
        """Return a JSON-serializable dict representation of this account."""
        return {
            "user_id": self.user_id,
            "cash": self.cash,
            "locked_cash": self.locked_cash,
            "asset": self.asset,
            "locked_asset": self.locked_asset,
        }
