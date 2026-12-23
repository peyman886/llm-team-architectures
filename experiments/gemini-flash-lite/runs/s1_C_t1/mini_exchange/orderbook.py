from typing import List, Optional, Tuple
from mini_exchange.models import Order, Side, OrderStatus


class OrderBook:
    def __init__(self):
        self.bids: List[Order] = []
        self.asks: List[Order] = []

    def add_order(self, order: Order) -> None:
        if order.side == Side.BUY:
            self.bids.append(order)
            # Sort bids: price DESC, order_id ASC
            self.bids.sort(key=lambda o: (-o.price, o.order_id))
        else:
            self.asks.append(order)
            # Sort asks: price ASC, order_id ASC
            self.asks.sort(key=lambda o: (o.price, o.order_id))

    def remove_order(self, order_id: int) -> Optional[Order]:
        for i, order in enumerate(self.bids):
            if order.order_id == order_id:
                return self.bids.pop(i)
        for i, order in enumerate(self.asks):
            if order.order_id == order_id:
                return self.asks.pop(i)
        return None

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

    def match_order(self, incoming: Order) -> List[Tuple[Order, Order, int, int]]:
        """
        Matches incoming order against resting orders in the book.
        Returns a list of tuples: (incoming, resting, trade_price, exec_qty).
        Mutates orders in place (or leaves them to be updated/handled by caller).
        """
        matches = []
        while incoming.remaining_qty > 0:
            if incoming.side == Side.BUY:
                if not self.asks:
                    break
                best_resting = self.asks[0]
                # BUY matches SELL where sell.price <= buy.price
                if best_resting.price > incoming.price:
                    break
            else:
                if not self.bids:
                    break
                best_resting = self.bids[0]
                # SELL matches BUY where buy.price >= sell.price
                if best_resting.price < incoming.price:
                    break

            exec_qty = min(incoming.remaining_qty, best_resting.remaining_qty)
            trade_price = best_resting.price

            matches.append((incoming, best_resting, trade_price, exec_qty))

            incoming.filled_qty += exec_qty
            incoming.remaining_qty -= exec_qty

            best_resting.filled_qty += exec_qty
            best_resting.remaining_qty -= exec_qty

            if best_resting.remaining_qty == 0:
                best_resting.status = OrderStatus.FILLED
                self.remove_order(best_resting.order_id)
            else:
                best_resting.status = OrderStatus.PARTIALLY_FILLED

        if incoming.remaining_qty == 0:
            incoming.status = OrderStatus.FILLED
        else:
            if incoming.filled_qty == 0:
                incoming.status = OrderStatus.OPEN
            else:
                incoming.status = OrderStatus.PARTIALLY_FILLED
            self.add_order(incoming)

        return matches
