from .models import Order, Side


class OrderBook:
    def __init__(self):
        # bids: list of Orders, sorted by price DESC, order_id ASC
        self.bids: list[Order] = []
        # asks: list of Orders, sorted by price ASC, order_id ASC
        self.asks: list[Order] = []

    def add(self, order: Order) -> None:
        if order.side == Side.BUY:
            # Insert into bids: price DESC, order_id ASC
            # Find position: after all orders with higher price,
            # and among same price, after orders with smaller order_id
            pos = 0
            for i, o in enumerate(self.bids):
                if o.price < order.price:
                    pos = i
                    break
                if o.price == order.price and o.order_id > order.order_id:
                    pos = i
                    break
                pos = i + 1
            self.bids.insert(pos, order)
        else:
            # Insert into asks: price ASC, order_id ASC
            pos = 0
            for i, o in enumerate(self.asks):
                if o.price > order.price:
                    pos = i
                    break
                if o.price == order.price and o.order_id > order.order_id:
                    pos = i
                    break
                pos = i + 1
            self.asks.insert(pos, order)

    def remove(self, order: Order) -> None:
        if order.side == Side.BUY:
            self.bids = [o for o in self.bids if o.order_id != order.order_id]
        else:
            self.asks = [o for o in self.asks if o.order_id != order.order_id]

    def get_matching_orders(self, incoming: Order) -> list[Order]:
        """Return list of resting orders that match the incoming order,
        in the correct price-time priority order."""
        matches = []
        if incoming.side == Side.BUY:
            # Match resting asks where ask.price <= incoming.price
            # Priority: lowest price ASC, then oldest order_id ASC
            candidates = [o for o in self.asks if o.price <= incoming.price]
            candidates.sort(key=lambda o: (o.price, o.order_id))
            matches = candidates
        else:
            # Match resting bids where bid.price >= incoming.price
            # Priority: highest price DESC, then oldest order_id ASC
            candidates = [o for o in self.bids if o.price >= incoming.price]
            candidates.sort(key=lambda o: (-o.price, o.order_id))
            matches = candidates
        return matches

    def get_orderbook_dict(self) -> dict:
        bids = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.bids
        ]
        asks = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.asks
        ]
        return {"bids": bids, "asks": asks}
