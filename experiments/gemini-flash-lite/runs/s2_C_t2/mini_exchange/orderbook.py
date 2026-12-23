from typing import List, Dict, Callable, Optional
from mini_exchange.models import Order, Trade, Account, Side, OrderStatus, OrderType

class OrderBook:
    def __init__(self) -> None:
        self.bids: List[Order] = []
        self.asks: List[Order] = []

    def add_order(self, order: Order) -> None:
        if order.side == Side.BUY:
            self.bids.append(order)
            # Bids: price DESC, order_id ASC
            self.bids.sort(key=lambda o: (-o.price, o.order_id))
        else:
            self.asks.append(order)
            # Asks: price ASC, order_id ASC
            self.asks.sort(key=lambda o: (o.price, o.order_id))

    def remove_order(self, order_id: int) -> Optional[Order]:
        for i, o in enumerate(self.bids):
            if o.order_id == order_id:
                return self.bids.pop(i)
        for i, o in enumerate(self.asks):
            if o.order_id == order_id:
                return self.asks.pop(i)
        return None

    def get_available_liquidity(self, side: str, price: int) -> int:
        total = 0
        if side == Side.BUY:
            for resting in self.asks:
                if resting.price <= price:
                    total += resting.remaining_qty
        else:
            for resting in self.bids:
                if resting.price >= price:
                    total += resting.remaining_qty
        return total

    def match(self, incoming: Order, accounts: Dict[str, Account], trade_id_generator: Callable[[], int]) -> List[Trade]:
        trades: List[Trade] = []

        if incoming.side == Side.BUY:
            while incoming.remaining_qty > 0 and self.asks and self.asks[0].price <= incoming.price:
                resting = self.asks[0]
                exec_qty = min(incoming.remaining_qty, resting.remaining_qty)
                trade_price = resting.price

                # Settlement
                buyer = accounts[incoming.user_id]
                seller = accounts[resting.user_id]

                # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
                buyer.locked_cash -= incoming.price * exec_qty
                buyer.cash += (incoming.price - trade_price) * exec_qty
                buyer.asset += exec_qty

                # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
                seller.locked_asset -= exec_qty
                seller.cash += trade_price * exec_qty

                # Update orders
                incoming.filled_qty += exec_qty
                incoming.remaining_qty -= exec_qty
                resting.filled_qty += exec_qty
                resting.remaining_qty -= exec_qty

                if resting.remaining_qty == 0:
                    resting.status = OrderStatus.FILLED
                    self.asks.pop(0)
                else:
                    resting.status = OrderStatus.PARTIALLY_FILLED

                if incoming.remaining_qty == 0:
                    incoming.status = OrderStatus.FILLED
                else:
                    if incoming.order_type == OrderType.IOC or incoming.order_type == "IOC":
                        incoming.status = OrderStatus.EXPIRED
                    else:
                        incoming.status = OrderStatus.PARTIALLY_FILLED

                trade = Trade(
                    trade_id=trade_id_generator(),
                    buy_order_id=incoming.order_id,
                    sell_order_id=resting.order_id,
                    buyer_id=incoming.user_id,
                    seller_id=resting.user_id,
                    price=trade_price,
                    quantity=exec_qty
                )
                trades.append(trade)

        else: # SELL
            while incoming.remaining_qty > 0 and self.bids and self.bids[0].price >= incoming.price:
                resting = self.bids[0]
                exec_qty = min(incoming.remaining_qty, resting.remaining_qty)
                trade_price = resting.price

                # Settlement
                buyer = accounts[resting.user_id]
                seller = accounts[incoming.user_id]

                # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
                buyer.locked_cash -= resting.price * exec_qty
                buyer.cash += (resting.price - trade_price) * exec_qty
                buyer.asset += exec_qty

                # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
                seller.locked_asset -= exec_qty
                seller.cash += trade_price * exec_qty

                # Update orders
                incoming.filled_qty += exec_qty
                incoming.remaining_qty -= exec_qty
                resting.filled_qty += exec_qty
                resting.remaining_qty -= exec_qty

                if resting.remaining_qty == 0:
                    resting.status = OrderStatus.FILLED
                    self.bids.pop(0)
                else:
                    resting.status = OrderStatus.PARTIALLY_FILLED

                if incoming.remaining_qty == 0:
                    incoming.status = OrderStatus.FILLED
                else:
                    if incoming.order_type == OrderType.IOC or incoming.order_type == "IOC":
                        incoming.status = OrderStatus.EXPIRED
                    else:
                        incoming.status = OrderStatus.PARTIALLY_FILLED

                trade = Trade(
                    trade_id=trade_id_generator(),
                    buy_order_id=resting.order_id,
                    sell_order_id=incoming.order_id,
                    buyer_id=resting.user_id,
                    seller_id=incoming.user_id,
                    price=trade_price,
                    quantity=exec_qty
                )
                trades.append(trade)

        return trades

    def get_orderbook_dict(self) -> dict:
        return {
            "bids": [
                {
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty
                }
                for o in self.bids
            ],
            "asks": [
                {
                    "order_id": o.order_id,
                    "user_id": o.user_id,
                    "price": o.price,
                    "remaining_qty": o.remaining_qty
                }
                for o in self.asks
            ]
        }
