from typing import List, Tuple, Dict, Any
from mini_exchange.models import Order, Trade, Side, OrderStatus

class OrderBook:
    def __init__(self):
        self.bids: List[Order] = []
        self.asks: List[Order] = []

    def add_order(self, order: Order) -> None:
        if order.side == Side.BUY:
            # Bids: price DESC, order_id ASC
            inserted = False
            for i, resting in enumerate(self.bids):
                if order.price > resting.price or (order.price == resting.price and order.order_id < resting.order_id):
                    self.bids.insert(i, order)
                    inserted = True
                    break
            if not inserted:
                self.bids.append(order)
        else:
            # Asks: price ASC, order_id ASC
            inserted = False
            for i, resting in enumerate(self.asks):
                if order.price < resting.price or (order.price == resting.price and order.order_id < resting.order_id):
                    self.asks.insert(i, order)
                    inserted = True
                    break
            if not inserted:
                self.asks.append(order)

    def remove_order(self, order_id: int) -> Order:
        for i, order in enumerate(self.bids):
            if order.order_id == order_id:
                return self.bids.pop(i)
        for i, order in enumerate(self.asks):
            if order.order_id == order_id:
                return self.asks.pop(i)
        raise ValueError(f"Order {order_id} not found in order book.")

    def match(self, incoming: Order) -> Tuple[List[Trade], List[Tuple[Order, int, int]]]:
        """
        Matches incoming order against resting orders, returning generated trades
        and execution details for settlement.
        Returns: (trades, execution_details)
        where execution_details is a list of tuples: (resting_order, trade_price, exec_qty)
        """
        trades: List[Trade] = []
        exec_details: List[Tuple[Order, int, int]] = []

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

            buyer_id = incoming.user_id if incoming.side == Side.BUY else best_resting.user_id
            seller_id = best_resting.user_id if incoming.side == Side.BUY else incoming.user_id
            buy_order_id = incoming.order_id if incoming.side == Side.BUY else best_resting.order_id
            sell_order_id = best_resting.order_id if incoming.side == Side.BUY else incoming.order_id

            trade = Trade(
                trade_id=0,
                buy_order_id=buy_order_id,
                sell_order_id=sell_order_id,
                buyer_id=buyer_id,
                seller_id=seller_id,
                price=trade_price,
                quantity=exec_qty
            )
            trades.append(trade)
            exec_details.append((best_resting, trade_price, exec_qty))

            # Update resting order
            best_resting.filled_qty += exec_qty
            best_resting.remaining_qty = best_resting.quantity - best_resting.filled_qty
            if best_resting.remaining_qty == 0:
                best_resting.status = OrderStatus.FILLED
                self.remove_order(best_resting.order_id)
            else:
                best_resting.status = OrderStatus.PARTIALLY_FILLED

            # Update incoming order
            incoming.filled_qty += exec_qty
            incoming.remaining_qty = incoming.quantity - incoming.filled_qty
            if incoming.remaining_qty == 0:
                incoming.status = OrderStatus.FILLED
            else:
                incoming.status = OrderStatus.PARTIALLY_FILLED

        return trades, exec_details

    def get_available_liquidity(self, side: str, price: int) -> int:
        total = 0
        if side == Side.BUY:
            # Compatible resting asks: sell.price <= buy.price
            for resting in self.asks:
                if resting.price <= price:
                    total += resting.remaining_qty
                else:
                    break
        else:
            # Compatible resting bids: buy.price >= sell.price
            for resting in self.bids:
                if resting.price >= price:
                    total += resting.remaining_qty
                else:
                    break
        return total

    def get_orderbook_dict(self) -> Dict[str, Any]:
        bids_list = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty
            }
            for o in self.bids
        ]
        asks_list = [
            {
                "order_id": o.order_id,
                "user_id": o.user_id,
                "price": o.price,
                "remaining_qty": o.remaining_qty
            }
            for o in self.asks
        ]
        return {
            "bids": bids_list,
            "asks": asks_list
        }
