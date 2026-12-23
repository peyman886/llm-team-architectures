from .models import Order, Side


class OrderBook:
    def __init__(self):
        self.bids: list[Order] = []
        self.asks: list[Order] = []

    def add_order(self, order: Order) -> None:
        if order.side == Side.BUY:
            self.bids.append(order)
            # Sort bids: price DESC, order_id ASC
            self.bids.sort(key=lambda o: (-o.price, o.order_id))
        else:
            self.asks.append(order)
            # Sort asks: price ASC, order_id ASC
            self.asks.sort(key=lambda o: (o.price, o.order_id))

    def remove_order(self, order_id: int) -> None:
        self.bids = [o for o in self.bids if o.order_id != order_id]
        self.asks = [o for o in self.asks if o.order_id != order_id]

    def get_matching_orders(self, side: str, price: int) -> list[Order]:
        if side == "BUY":
            # Incoming BUY matches resting SELLs where ask.price <= buy.price
            # Already sorted by price ASC, order_id ASC
            return [o for o in self.asks if o.price <= price]
        else:
            # Incoming SELL matches resting BUYs where bid.price >= sell.price
            # Already sorted by price DESC, order_id ASC
            return [o for o in self.bids if o.price >= price]

    def get_available_liquidity(self, side: str, price: int) -> int:
        """Returns the sum of remaining_qty of all resting orders that would match.
        
        If side='BUY', sums remaining_qty of asks where ask.price <= price.
        If side='SELL', sums remaining_qty of bids where bid.price >= price.
        """
        if side == "BUY":
            return sum(o.remaining_qty for o in self.asks if o.price <= price)
        else:
            return sum(o.remaining_qty for o in self.bids if o.price >= price)

    def get_orderbook_dict(self) -> dict:
        return {
            "bids": [
                {
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty,
                }
                for o in self.bids
            ],
            "asks": [
                {
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty,
                }
                for o in self.asks
            ],
        }
