from __future__ import annotations
from typing import List, Dict, Any, Optional
from mini_exchange.models import Order

class OrderBook:
    def __init__(self):
        # Bids: list of Order (BUY), sorted by price DESC, then order_id ASC
        self.bids: List[Order] = []
        # Asks: list of Order (SELL), sorted by price ASC, then order_id ASC
        self.asks: List[Order] = []

    def add_order(self, order: Order) -> None:
        if order.side == "BUY":
            self.bids.append(order)
            self._sort_bids()
        elif order.side == "SELL":
            self.asks.append(order)
            self._sort_asks()

    def remove_order(self, order_id: int) -> Optional[Order]:
        for i, o in enumerate(self.bids):
            if o.order_id == order_id:
                return self.bids.pop(i)
        for i, o in enumerate(self.asks):
            if o.order_id == order_id:
                return self.asks.pop(i)
        return None

    def _sort_bids(self) -> None:
        # Bids: price DESC, order_id ASC
        self.bids.sort(key=lambda o: (-o.price, o.order_id))

    def _sort_asks(self) -> None:
        # Asks: price ASC, order_id ASC
        self.asks.sort(key=lambda o: (o.price, o.order_id))

    def get_orderbook_dict(self) -> dict:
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
        return {"bids": bids_list, "asks": asks_list}
