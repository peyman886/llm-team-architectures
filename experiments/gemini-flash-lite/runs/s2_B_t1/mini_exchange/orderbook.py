from collections import defaultdict
from typing import List, Dict, Any, Optional
from mini_exchange.models import Side, OrderStatus, Order, validate_int

class OrderBook:
    def __init__(self):
        # We store active orders by order_id for quick lookup / removal
        self.orders: Dict[int, Order] = {}
        # Bids: price -> list of Orders (price DESC, time ASC)
        # Asks: price -> list of Orders (price ASC, time ASC)
        # To maintain efficiency and correctness, we can maintain lists per price level.
        self.bids_by_price: Dict[int, List[Order]] = defaultdict(list)
        self.asks_by_price: Dict[int, List[Order]] = defaultdict(list)

    def add_order(self, order: Order) -> None:
        self.orders[order.order_id] = order
        if order.side == Side.BUY.value:
            self.bids_by_price[order.price].append(order)
        else:
            self.asks_by_price[order.price].append(order)

    def remove_order(self, order_id: int) -> Optional[Order]:
        order = self.orders.pop(order_id, None)
        if not order:
            return None
        if order.side == Side.BUY.value:
            lst = self.bids_by_price[order.price]
            if order in lst:
                lst.remove(order)
            if not lst:
                del self.bids_by_price[order.price]
        else:
            lst = self.asks_by_price[order.price]
            if order in lst:
                lst.remove(order)
            if not lst:
                del self.asks_by_price[order.price]
        return order

    def get_best_bid(self) -> Optional[Order]:
        if not self.bids_by_price:
            return None
        best_price = max(self.bids_by_price.keys())
        lst = self.bids_by_price[best_price]
        return lst[0] if lst else None

    def get_best_ask(self) -> Optional[Order]:
        if not self.asks_by_price:
            return None
        best_price = min(self.asks_by_price.keys())
        lst = self.asks_by_price[best_price]
        return lst[0] if lst else None

    def get_orderbook_dict(self) -> dict:
        # Bids: price DESC, then order_id ASC
        bids_flat = []
        for price in sorted(self.bids_by_price.keys(), reverse=True):
            # Sort orders at same price by order_id ASC (should already be chronological)
            sorted_orders = sorted(self.bids_by_price[price], key=lambda o: o.order_id)
            for o in sorted_orders:
                bids_flat.append({
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty,
                })

        # Asks: price ASC, then order_id ASC
        asks_flat = []
        for price in sorted(self.asks_by_price.keys()):
            sorted_orders = sorted(self.asks_by_price[price], key=lambda o: o.order_id)
            for o in sorted_orders:
                asks_flat.append({
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty,
                })

        return {
            "bids": bids_flat,
            "asks": asks_flat,
        }
