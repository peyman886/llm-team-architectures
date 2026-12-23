from typing import List, Dict, Any, Optional
from .models import Order, Trade, Side, OrderStatus


class OrderBook:
    def __init__(self):
        # We store active orders in dictionaries by order_id for O(1) lookup/cancellation
        self.bids: Dict[int, Order] = {}
        self.asks: Dict[int, Order] = {}

    def get_orderbook(self) -> Dict[str, List[Dict[str, Any]]]:
        # Bids sorted by price DESC, then order_id ASC
        sorted_bids = sorted(
            self.bids.values(),
            key=lambda o: (-o.price, o.order_id)
        )
        # Asks sorted by price ASC, then order_id ASC
        sorted_asks = sorted(
            self.asks.values(),
            key=lambda o: (o.price, o.order_id)
        )

        return {
            "bids": [
                {
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty,
                }
                for o in sorted_bids
            ],
            "asks": [
                {
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty,
                }
                for o in sorted_asks
            ],
        }

    def add_order(self, order: Order):
        if order.side == Side.BUY:
            self.bids[order.order_id] = order
        else:
            self.asks[order.order_id] = order

    def remove_order(self, order_id: int) -> Optional[Order]:
        if order_id in self.bids:
            return self.bids.pop(order_id)
        if order_id in self.asks:
            return self.asks.pop(order_id)
        return None

    def get_matching_orders(self, incoming: Order) -> List[Order]:
        """
        Returns resting orders eligible for matching against the incoming order,
        sorted in priority order:
        - Incoming BUY matches lowest SELL (price ASC, order_id ASC) where sell.price <= buy.price
        - Incoming SELL matches highest BUY (price DESC, order_id ASC) where buy.price >= sell.price
        """
        if incoming.side == Side.BUY:
            # Eligible asks: sell.price <= buy.price
            eligible = [o for o in self.asks.values() if o.price <= incoming.price]
            # Sorted by price ASC, then order_id ASC
            eligible.sort(key=lambda o: (o.price, o.order_id))
            return eligible
        else:
            # Eligible bids: buy.price >= sell.price
            eligible = [o for o in self.bids.values() if o.price >= incoming.price]
            # Sorted by price DESC, then order_id ASC
            eligible.sort(key=lambda o: (-o.price, o.order_id))
            return eligible
