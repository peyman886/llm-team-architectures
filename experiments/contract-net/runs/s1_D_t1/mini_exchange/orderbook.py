"""Order book implementation for the mini_exchange package."""

from .models import Order, Side


class OrderBook:
    """Maintains the order book with bids and asks using price-time priority."""

    def __init__(self):
        """Initialize empty bids and asks lists."""
        self.bids = []  # List of BUY orders
        self.asks = []  # List of SELL orders

    def add_order(self, order: Order) -> None:
        """Add order to the appropriate side of the book.
        
        Args:
            order: The Order to add to the book.
        """
        if order.side == Side.BUY:
            self.bids.append(order)
        else:
            self.asks.append(order)

    def remove_order(self, order_id: int) -> None:
        """Remove order from the book by order_id.
        
        Args:
            order_id: The ID of the order to remove.
        """
        self.bids = [o for o in self.bids if o.order_id != order_id]
        self.asks = [o for o in self.asks if o.order_id != order_id]

    def get_matching_orders(self, incoming_order: Order) -> list:
        """Returns list of resting orders that match the incoming order,
        in correct price-time priority order.
        
        For BUY: asks where ask.price <= incoming.price, 
                 sorted by price ASC then order_id ASC.
        For SELL: bids where bid.price >= incoming.price, 
                  sorted by price DESC then order_id ASC.
        
        Args:
            incoming_order: The incoming order to find matches for.
            
        Returns:
            List of matching resting orders in priority order.
        """
        if incoming_order.side == Side.BUY:
            # Match against asks where ask.price <= incoming.price
            matching = [
                ask for ask in self.asks 
                if ask.price <= incoming_order.price
            ]
            # Sort by price ASC, then order_id ASC (oldest first)
            matching.sort(key=lambda o: (o.price, o.order_id))
            return matching
        else:
            # Match against bids where bid.price >= incoming.price
            matching = [
                bid for bid in self.bids 
                if bid.price >= incoming_order.price
            ]
            # Sort by price DESC, then order_id ASC (oldest first)
            matching.sort(key=lambda o: (-o.price, o.order_id))
            return matching

    def get_order(self, order_id: int) -> Order | None:
        """Returns the Order with given order_id from the book, or None if not found.
        
        Args:
            order_id: The ID of the order to find.
            
        Returns:
            The Order if found, None otherwise.
        """
        for order in self.bids:
            if order.order_id == order_id:
                return order
        for order in self.asks:
            if order.order_id == order_id:
                return order
        return None

    def to_dict(self) -> dict:
        """Returns the order book as a dictionary with bids and asks.
        
        bids: sorted by price DESC, order_id ASC
        asks: sorted by price ASC, order_id ASC
        
        Returns:
            Dictionary with 'bids' and 'asks' keys containing order summaries.
        """
        # Sort bids: price DESC, order_id ASC
        sorted_bids = sorted(self.bids, key=lambda o: (-o.price, o.order_id))
        # Sort asks: price ASC, order_id ASC
        sorted_asks = sorted(self.asks, key=lambda o: (o.price, o.order_id))
        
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
