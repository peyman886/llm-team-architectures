from typing import Any

class Side:
    BUY = "BUY"
    SELL = "SELL"

class OrderType:
    LIMIT = "LIMIT"
    IOC = "IOC"
    FOK = "FOK"

class OrderStatus:
    OPEN = "OPEN"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    EXPIRED = "EXPIRED"

class Account:
    def __init__(self, user_id: str, cash: int = 0, asset: int = 0) -> None:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if not isinstance(cash, int) or isinstance(cash, bool) or cash < 0:
            raise ValueError("cash must be a non-negative strict int")
        if not isinstance(asset, int) or isinstance(asset, bool) or asset < 0:
            raise ValueError("asset must be a non-negative strict int")
        
        self.user_id: str = user_id
        self.cash: int = cash
        self.locked_cash: int = 0
        self.asset: int = asset
        self.locked_asset: int = 0

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "cash": self.cash,
            "locked_cash": self.locked_cash,
            "asset": self.asset,
            "locked_asset": self.locked_asset
        }

class Order:
    def __init__(self, order_id: int, user_id: str, side: str, order_type: str, price: int, quantity: int) -> None:
        self.order_id: int = order_id
        self.user_id: str = user_id
        self.side: str = side
        self.order_type: str = order_type
        self.price: int = price
        self.quantity: int = quantity
        self.filled_qty: int = 0
        self.remaining_qty: int = quantity
        self.status: str = OrderStatus.OPEN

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
            "status": self.status
        }

class Trade:
    def __init__(self, trade_id: int, buy_order_id: int, sell_order_id: int, buyer_id: str, seller_id: str, price: int, quantity: int) -> None:
        self.trade_id: int = trade_id
        self.buy_order_id: int = buy_order_id
        self.sell_order_id: int = sell_order_id
        self.buyer_id: str = buyer_id
        self.seller_id: str = seller_id
        self.price: int = price
        self.quantity: int = quantity

    def to_dict(self) -> dict:
        return {
            "trade_id": self.trade_id,
            "buy_order_id": self.buy_order_id,
            "sell_order_id": self.sell_order_id,
            "buyer_id": self.buyer_id,
            "seller_id": self.seller_id,
            "price": self.price,
            "quantity": self.quantity
        }
