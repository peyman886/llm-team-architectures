from mini_exchange.models import Order, Side, OrderStatus


class OrderBook:
    def __init__(self):
        self.bids: list[Order] = []
        self.asks: list[Order] = []

    def add_order(self, order: Order) -> None:
        if order.side == Side.BUY:
            # Insert into bids: price DESC, order_id ASC
            insert_idx = 0
            for i, existing in enumerate(self.bids):
                if (order.price > existing.price) or \
                   (order.price == existing.price and order.order_id < existing.order_id):
                    insert_idx = i
                    break
                insert_idx = i + 1
            self.bids.insert(insert_idx, order)
        else:
            # Insert into asks: price ASC, order_id ASC
            insert_idx = 0
            for i, existing in enumerate(self.asks):
                if (order.price < existing.price) or \
                   (order.price == existing.price and order.order_id < existing.order_id):
                    insert_idx = i
                    break
                insert_idx = i + 1
            self.asks.insert(insert_idx, order)

    def remove_order(self, order_id: int) -> None:
        for i, order in enumerate(self.bids):
            if order.order_id == order_id:
                self.bids.pop(i)
                return
        for i, order in enumerate(self.asks):
            if order.order_id == order_id:
                self.asks.pop(i)
                return
        raise ValueError(f"Order {order_id} not found in orderbook")

    def get_matching_orders(self, side: Side, price: int) -> list[Order]:
        if side == Side.BUY:
            # Match against resting SELL orders where sell.price <= price
            # Sorted by price ASC, then order_id ASC
            candidates = [o for o in self.asks if o.price <= price]
            candidates.sort(key=lambda o: (o.price, o.order_id))
            return candidates
        else:
            # Match against resting BUY orders where buy.price >= price
            # Sorted by price DESC, then order_id ASC
            candidates = [o for o in self.bids if o.price >= price]
            candidates.sort(key=lambda o: (-o.price, o.order_id))
            return candidates

    def get_available_liquidity(self, side: Side, price: int) -> int:
        if side == Side.BUY:
            return sum(o.remaining_qty for o in self.asks if o.price <= price)
        else:
            return sum(o.remaining_qty for o in self.bids if o.price >= price)

    def get_order(self, order_id: int) -> Order | None:
        for order in self.bids:
            if order.order_id == order_id:
                return order
        for order in self.asks:
            if order.order_id == order_id:
                return order
        return None

    def get_orderbook_snapshot(self) -> dict:
        bids = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in sorted(self.bids, key=lambda o: (-o.price, o.order_id))
        ]
        asks = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in sorted(self.asks, key=lambda o: (o.price, o.order_id))
        ]
        return {"bids": bids, "asks": asks}
