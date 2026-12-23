from .models import Order, Side


class OrderBook:
    def __init__(self):
        self._bids: list[Order] = []  # price DESC, order_id ASC
        self._asks: list[Order] = []  # price ASC, order_id ASC

    def add(self, order: Order) -> None:
        if order.side == Side.BUY:
            self._bids.append(order)
            self._bids.sort(key=lambda o: (-o.price, o.order_id))
        else:
            self._asks.append(order)
            self._asks.sort(key=lambda o: (o.price, o.order_id))

    def remove(self, order: Order) -> None:
        if order.side == Side.BUY:
            self._bids = [o for o in self._bids if o.order_id != order.order_id]
        else:
            self._asks = [o for o in self._asks if o.order_id != order.order_id]

    def get_matching_orders(self, incoming: Order) -> list[Order]:
        """Return resting orders that match the incoming order, in priority order."""
        if incoming.side == Side.BUY:
            # Match resting SELLs where sell.price <= buy.price
            # Ordered by lowest price ASC, then oldest order_id ASC
            matches = [o for o in self._asks if o.price <= incoming.price]
            matches.sort(key=lambda o: (o.price, o.order_id))
            return matches
        else:
            # Match resting BUYs where buy.price >= sell.price
            # Ordered by highest price DESC, then oldest order_id ASC
            matches = [o for o in self._bids if o.price >= incoming.price]
            matches.sort(key=lambda o: (-o.price, o.order_id))
            return matches

    def get_bids(self) -> list[Order]:
        """Return bids sorted by price DESC, order_id ASC."""
        return sorted(self._bids, key=lambda o: (-o.price, o.order_id))

    def get_asks(self) -> list[Order]:
        """Return asks sorted by price ASC, order_id ASC."""
        return sorted(self._asks, key=lambda o: (o.price, o.order_id))
