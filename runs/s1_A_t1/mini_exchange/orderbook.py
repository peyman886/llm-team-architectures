from .models import Order, Side, OrderStatus


class OrderBook:
    def __init__(self):
        # bids: list of orders, sorted by price DESC, order_id ASC
        self.bids: list[Order] = []
        # asks: list of orders, sorted by price ASC, order_id ASC
        self.asks: list[Order] = []

    def add_order(self, order: Order):
        if order.side == Side.BUY:
            self.bids.append(order)
            self.bids.sort(key=lambda o: (-o.price, o.order_id))
        else:
            self.asks.append(order)
            self.asks.sort(key=lambda o: (o.price, o.order_id))

    def remove_order(self, order: Order):
        if order.side == Side.BUY:
            self.bids = [o for o in self.bids if o.order_id != order.order_id]
        else:
            self.asks = [o for o in self.asks if o.order_id != order.order_id]

    def get_matching_orders(self, incoming: Order) -> list[Order]:
        """Return list of resting orders that match the incoming order, in priority order."""
        matches = []
        if incoming.side == Side.BUY:
            # Match resting SELLs where sell.price <= buy.price
            # Ordered by lowest price ASC, then oldest order_id ASC
            candidates = [o for o in self.asks if o.price <= incoming.price]
            candidates.sort(key=lambda o: (o.price, o.order_id))
            matches = candidates
        else:
            # Match resting BUYs where buy.price >= sell.price
            # Ordered by highest price DESC, then oldest order_id ASC
            candidates = [o for o in self.bids if o.price >= incoming.price]
            candidates.sort(key=lambda o: (-o.price, o.order_id))
            matches = candidates
        return matches

    def get_bids_snapshot(self) -> list[dict]:
        return [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.bids
        ]

    def get_asks_snapshot(self) -> list[dict]:
        return [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.asks
        ]
