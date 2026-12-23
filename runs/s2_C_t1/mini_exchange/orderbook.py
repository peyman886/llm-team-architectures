"""Order book with price-time priority matching and removal."""

from mini_exchange.models import Order, Side


class OrderBook:
    """Manages the order book with price-time priority.

    Does NOT mutate Order objects (filled_qty, remaining_qty, status) —
    that is exchange.py's responsibility. Does NOT mutate Account objects.
    Only manages insertion, removal, and querying of orders.
    """

    def __init__(self):
        """Initializes empty bids and asks lists."""
        self.bids: list[Order] = []
        self.asks: list[Order] = []

    def add_order(self, order: Order) -> None:
        """Inserts the order into bids (if Side.BUY) or asks (if Side.SELL)
        maintaining price-time priority:
        - bids sorted by price DESC then order_id ASC
        - asks sorted by price ASC then order_id ASC
        """
        if order.side == Side.BUY:
            self.bids.append(order)
            # Sort: price DESC, then order_id ASC
            self.bids.sort(key=lambda o: (-o.price, o.order_id))
        else:
            self.asks.append(order)
            # Sort: price ASC, then order_id ASC
            self.asks.sort(key=lambda o: (o.price, o.order_id))

    def remove_order(self, order_id: int) -> None:
        """Removes the order with the given order_id from whichever side
        (bids or asks) it resides. Does nothing if order_id is not found."""
        self.bids = [o for o in self.bids if o.order_id != order_id]
        self.asks = [o for o in self.asks if o.order_id != order_id]

    def get_matching_orders(self, incoming: Order) -> list[Order]:
        """Returns a list of resting orders that match the incoming order,
        in the correct matching priority order, WITHOUT removing them from
        the book.

        For BUY incoming: resting SELLs where sell.price <= incoming.price,
        sorted by price ASC then order_id ASC.

        For SELL incoming: resting BUYs where buy.price >= incoming.price,
        sorted by price DESC then order_id ASC.
        """
        if incoming.side == Side.BUY:
            # Match against asks where ask.price <= incoming.price
            matches = [o for o in self.asks if o.price <= incoming.price]
            # Already sorted by price ASC, order_id ASC in the asks list
            return matches
        else:
            # Match against bids where bid.price >= incoming.price
            matches = [o for o in self.bids if o.price >= incoming.price]
            # Already sorted by price DESC, order_id ASC in the bids list
            return matches

    def get_available_liquidity(self, incoming: Order) -> int:
        """Returns the total available quantity (sum of remaining_qty) of
        resting orders that would match the incoming order, without removing
        them. Used by exchange.py for FOK pre-check.

        For BUY incoming: sum of remaining_qty of resting SELLs where
        sell.price <= incoming.price.

        For SELL incoming: sum of remaining_qty of resting BUYs where
        buy.price >= incoming.price.
        """
        if incoming.side == Side.BUY:
            return sum(o.remaining_qty for o in self.asks if o.price <= incoming.price)
        else:
            return sum(o.remaining_qty for o in self.bids if o.price >= incoming.price)

    def get_bids_snapshot(self) -> list[dict]:
        """Returns a list of dicts with keys order_id, user_id, price,
        remaining_qty for each bid, sorted by price DESC then order_id ASC."""
        return [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.bids
        ]

    def get_asks_snapshot(self) -> list[dict]:
        """Returns a list of dicts with keys order_id, user_id, price,
        remaining_qty for each ask, sorted by price ASC then order_id ASC."""
        return [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty,
            }
            for o in self.asks
        ]
