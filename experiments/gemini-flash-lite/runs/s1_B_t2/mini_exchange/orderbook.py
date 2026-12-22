from typing import List, Dict, Any, Optional
from .models import Order, Side, OrderStatus

class OrderBook:
    def __init__(self):
        self.bids: List[Order] = []  # BUY orders
        self.asks: List[Order] = []  # SELL orders

    def add_order(self, order: Order):
        if order.side == Side.BUY.value:
            self.bids.append(order)
            self._sort_bids()
        else:
            self.asks.append(order)
            self._sort_asks()

    def remove_order(self, order_id: int) -> Optional[Order]:
        for i, order in enumerate(self.bids):
            if order.order_id == order_id:
                return self.bids.pop(i)
        for i, order in enumerate(self.asks):
            if order.order_id == order_id:
                return self.asks.pop(i)
        return None

    def get_order(self, order_id: int) -> Optional[Order]:
        for order in self.bids:
            if order.order_id == order_id:
                return order
        for order in self.asks:
            if order.order_id == order_id:
                return order
        return None

    def _sort_bids(self):
        # Bids: highest price DESC, then lowest order_id ASC
        self.bids.sort(key=lambda o: (-o.price, o.order_id))

    def _sort_asks(self):
        # Asks: lowest price ASC, then lowest order_id ASC
        self.asks.sort(key=lambda o: (o.price, o.order_id))

    def get_snapshot(self) -> dict:
        bids_list = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.bids
        ]
        asks_list = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.asks
        ]
        return {
            "bids": bids_list,
            "asks": asks_list,
        }
