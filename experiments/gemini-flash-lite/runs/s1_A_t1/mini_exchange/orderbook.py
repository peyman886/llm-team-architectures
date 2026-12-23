from typing import Dict, List, Optional
from mini_exchange.models import Order, Side, OrderStatus


class OrderBook:
    def __init__(self):
        # bids: list of buy orders
        # asks: list of sell orders
        self.bids: List[Order] = []
        self.asks: List[Order] = []
        self.orders_map: Dict[int, Order] = {}

    def get_order(self, order_id: int) -> Optional[Order]:
        return self.orders_map.get(order_id)

    def add_order(self, order: Order):
        self.orders_map[order.order_id] = order
        if order.side == Side.BUY.value:
            self.bids.append(order)
            self._sort_bids()
        else:
            self.asks.append(order)
            self._sort_asks()

    def remove_order(self, order_id: int) -> Optional[Order]:
        order = self.orders_map.pop(order_id, None)
        if order:
            if order.side == Side.BUY.value:
                if order in self.bids:
                    self.bids.remove(order)
            else:
                if order in self.asks:
                    self.asks.remove(order)
        return order

    def _sort_bids(self):
        # Bids: price DESC, order_id ASC
        self.bids.sort(key=lambda o: (-o.price, o.order_id))

    def _sort_asks(self):
        # Asks: price ASC, order_id ASC
        self.asks.sort(key=lambda o: (o.price, o.order_id))

    def get_best_bid(self) -> Optional[Order]:
        return self.bids[0] if self.bids else None

    def get_best_ask(self) -> Optional[Order]:
        return self.asks[0] if self.asks else None

    def to_dict(self) -> dict:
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
