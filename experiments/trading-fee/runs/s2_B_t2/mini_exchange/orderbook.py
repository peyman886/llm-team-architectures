from .models import Order, Side


class OrderBook:
    def __init__(self):
        self.bids: list[Order] = []  # BUY orders
        self.asks: list[Order] = []  # SELL orders

    def add_order(self, order: Order):
        if order.side == Side.BUY:
            self.bids.append(order)
            # Sort: price DESC, then order_id ASC
            self.bids.sort(key=lambda o: (-o.price, o.order_id))
        else:
            self.asks.append(order)
            # Sort: price ASC, then order_id ASC
            self.asks.sort(key=lambda o: (o.price, o.order_id))

    def remove_order(self, order: Order):
        if order.side == Side.BUY:
            self.bids = [o for o in self.bids if o.order_id != order.order_id]
        else:
            self.asks = [o for o in self.asks if o.order_id != order.order_id]

    def get_matching_orders(self, incoming: Order) -> list[Order]:
        """Return resting orders that match the incoming order, in priority order."""
        matches = []
        if incoming.side == Side.BUY:
            # Match resting SELLs where sell.price <= buy.price
            # Priority: lowest price ASC, then oldest order_id ASC
            candidates = [o for o in self.asks if o.price <= incoming.price]
            candidates.sort(key=lambda o: (o.price, o.order_id))
            matches = candidates
        else:
            # Match resting BUYs where buy.price >= sell.price
            # Priority: highest price DESC, then oldest order_id ASC
            candidates = [o for o in self.bids if o.price >= incoming.price]
            candidates.sort(key=lambda o: (-o.price, o.order_id))
            matches = candidates
        return matches

    def get_bids_dict(self) -> list[dict]:
        """Return bids sorted by price DESC, order_id ASC."""
        sorted_bids = sorted(self.bids, key=lambda o: (-o.price, o.order_id))
        return [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in sorted_bids
        ]

    def get_asks_dict(self) -> list[dict]:
        """Return asks sorted by price ASC, order_id ASC."""
        sorted_asks = sorted(self.asks, key=lambda o: (o.price, o.order_id))
        return [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in sorted_asks
        ]
