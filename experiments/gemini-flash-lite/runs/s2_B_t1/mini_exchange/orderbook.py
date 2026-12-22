from typing import List, Dict, Any
from .models import Order, Side, OrderStatus

class OrderBook:
    def __init__(self):
        # Bids: price DESC, order_id ASC
        # Asks: price ASC, order_id ASC
        self.bids: List[Order] = []
        self.asks: List[Order] = []

    def add_order(self, order: Order):
        if order.side == Side.BUY.value:
            self.bids.append(order)
            self._sort_bids()
        else:
            self.asks.append(order)
            self._sort_asks()

    def remove_order(self, order_id: int):
        self.bids = [o for o in self.bids if o.order_id != order_id]
        self.asks = [o for o in self.asks if o.order_id != order_id]

    def _sort_bids(self):
        # price DESC, order_id ASC
        self.bids.sort(key=lambda o: (-o.price, o.order_id))

    def _sort_asks(self):
        # price ASC, order_id ASC
        self.asks.sort(key=lambda o: (o.price, o.order_id))

    def get_best_ask(self) -> Order | None:
        return self.asks[0] if self.asks else None

    def get_best_bid(self) -> Order | None:
        return self.bids[0] if self.bids else None

    def get_available_qty(self, side: str, price: int) -> int:
        total = 0
        if side == Side.BUY.value:
            for ask in self.asks:
                if ask.price <= price:
                    total += ask.remaining_qty
                else:
                    break
        else:
            for bid in self.bids:
                if bid.price >= price:
                    total += bid.remaining_qty
                else:
                    break
        return total

    def get_book_dict(self) -> Dict[str, Any]:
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
