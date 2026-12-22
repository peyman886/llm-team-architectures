from typing import List, Dict, Any, Optional, Tuple
from .models import Order, Side, OrderStatus

class OrderBook:
    def __init__(self):
        # We can store bids and asks as lists of Order objects or dictionaries.
        # Keeping Order objects directly makes manipulation cleaner.
        self.bids: List[Order] = []  # BUY orders
        self.asks: List[Order] = []  # SELL orders

    def add_order(self, order: Order) -> None:
        if order.side == Side.BUY:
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

    def _sort_bids(self) -> None:
        # Bids: price DESC, order_id ASC
        self.bids.sort(key=lambda o: (-o.price, o.order_id))

    def _sort_asks(self) -> None:
        # Asks: price ASC, order_id ASC
        self.asks.sort(key=lambda o: (o.price, o.order_id))

    def peek_best_match(self, incoming: Order) -> Optional[Order]:
        if incoming.side == Side.BUY:
            # Matches lowest ask where ask.price <= buy.price
            if not self.asks:
                return None
            best_ask = self.asks[0]
            if best_ask.price <= incoming.price:
                return best_ask
        else:
            # Matches highest bid where buy.price >= sell.price
            if not self.bids:
                return None
            best_bid = self.bids[0]
            if best_bid.price >= incoming.price:
                return best_bid
        return None

    def remove_filled_orders(self) -> None:
        self.bids = [o for o in self.bids if o.remaining_qty > 0]
        self.asks = [o for o in self.asks if o.remaining_qty > 0]

    def to_dict(self) -> Dict[str, List[Dict[str, Any]]]:
        # bids: price DESC, order_id ASC
        # schema: [{"order_id": int, "user_id": str, "price": int, "remaining_qty": int}, ...]
        bids_list = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.bids if o.remaining_qty > 0
        ]
        asks_list = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.asks if o.remaining_qty > 0
        ]
        return {
            "bids": bids_list,
            "asks": asks_list,
        }
