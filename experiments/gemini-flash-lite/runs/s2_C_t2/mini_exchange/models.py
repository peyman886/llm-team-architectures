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


def _validate_strict_int(val, name):
    if not isinstance(val, int) or isinstance(val, bool):
        raise ValueError(f"{name} must be a strict int, got {type(val)}")


class Account:
    def __init__(self, user_id: str, cash: int, asset: int):
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        _validate_strict_int(cash, "cash")
        _validate_strict_int(asset, "asset")
        if cash < 0 or asset < 0:
            raise ValueError("cash and asset must be non-negative")
        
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
            "locked_asset": self.locked_asset
        }


class Order:
    def __init__(self, order_id: int, user_id: str, side: str, order_type: str, price: int, quantity: int):
        _validate_strict_int(order_id, "order_id")
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if side not in (Side.BUY, Side.SELL):
            raise ValueError(f"Invalid side: {side}")
        if order_type not in (OrderType.LIMIT, OrderType.IOC, OrderType.FOK):
            raise ValueError(f"Invalid order_type: {order_type}")
        _validate_strict_int(price, "price")
        _validate_strict_int(quantity, "quantity")
        if price <= 0 or quantity <= 0:
            raise ValueError("price and quantity must be positive")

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
            "side": self.side,
            "order_type": self.order_type,
            "price": self.price,
            "quantity": self.quantity,
            "filled_qty": self.filled_qty,
            "remaining_qty": self.remaining_qty,
            "status": self.status
        }


class Trade:
    def __init__(self, trade_id: int, buy_order_id: int, sell_order_id: int, buyer_id: str, seller_id: str, price: int, quantity: int):
        _validate_strict_int(trade_id, "trade_id")
        _validate_strict_int(buy_order_id, "buy_order_id")
        _validate_strict_int(sell_order_id, "sell_order_id")
        if not isinstance(buyer_id, str) or not buyer_id:
            raise ValueError("buyer_id must be a non-empty string")
        if not isinstance(seller_id, str) or not seller_id:
            raise ValueError("seller_id must be a non-empty string")
        _validate_strict_int(price, "price")
        _validate_strict_int(quantity, "quantity")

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
            "quantity": self.quantity
        }
