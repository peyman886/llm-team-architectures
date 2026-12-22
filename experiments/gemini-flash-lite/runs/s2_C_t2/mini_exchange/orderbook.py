from mini_exchange.models import Order, Side, Trade, OrderStatus, Account


class OrderBook:
    def __init__(self):
        self.bids: list[Order] = []
        self.asks: list[Order] = []

    def add_order(self, order: Order) -> None:
        if order.side == Side.BUY:
            # Bids: price DESC, order_id ASC
            inserted = False
            for i, existing in enumerate(self.bids):
                if order.price > existing.price or (order.price == existing.price and order.order_id < existing.order_id):
                    self.bids.insert(i, order)
                    inserted = True
                    break
            if not inserted:
                self.bids.append(order)
        else:
            # Asks: price ASC, order_id ASC
            inserted = False
            for i, existing in enumerate(self.asks):
                if order.price < existing.price or (order.price == existing.price and order.order_id < existing.order_id):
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
        raise ValueError(f"Order {order_id} not found in orderbook")

    def get_available_liquidity(self, side: str, price: int) -> int:
        available = 0
        if side == Side.BUY:
            # Compatible resting orders: asks with sell.price <= buy.price
            for resting in self.asks:
                if resting.price <= price:
                    available += resting.remaining_qty
                else:
                    break
        else:
            # Compatible resting orders: bids with buy.price >= sell.price
            for resting in self.bids:
                if resting.price >= price:
                    available += resting.remaining_qty
                else:
                    break
        return available

    def match(self, incoming_order: Order, accounts: dict[str, Account], trades_list: list[Trade], next_trade_id_func) -> list[Trade]:
        executed_trades = []

        if incoming_order.side == Side.BUY:
            # Match against asks: sell.price <= buy.price, lowest price ASC then order_id ASC
            while incoming_order.remaining_qty > 0 and self.asks and self.asks[0].price <= incoming_order.price:
                resting = self.asks[0]
                exec_qty = min(incoming_order.remaining_qty, resting.remaining_qty)

                trade_id = next_trade_id_func()
                trade = Trade(
                    trade_id=trade_id,
                    buy_order_id=incoming_order.order_id,
                    sell_order_id=resting.order_id,
                    buyer_id=incoming_order.user_id,
                    seller_id=resting.user_id,
                    price=resting.price,
                    quantity=exec_qty
                )
                executed_trades.append(trade)
                trades_list.append(trade)

                # Settlement
                buyer_acc = accounts[incoming_order.user_id]
                seller_acc = accounts[resting.user_id]

                trade_price = resting.price

                buyer_acc.locked_cash -= incoming_order.price * exec_qty
                buyer_acc.cash += (incoming_order.price - trade_price) * exec_qty
                buyer_acc.asset += exec_qty

                seller_acc.locked_asset -= exec_qty
                seller_acc.cash += trade_price * exec_qty

                incoming_order.filled_qty += exec_qty
                incoming_order.remaining_qty -= exec_qty
                resting.filled_qty += exec_qty
                resting.remaining_qty -= exec_qty

                if resting.remaining_qty == 0:
                    resting.status = OrderStatus.FILLED
                    self.asks.pop(0)
                else:
                    resting.status = OrderStatus.PARTIALLY_FILLED

        else:
            # Match against bids: buy.price >= sell.price, highest price DESC then order_id ASC
            while incoming_order.remaining_qty > 0 and self.bids and self.bids[0].price >= incoming_order.price:
                resting = self.bids[0]
                exec_qty = min(incoming_order.remaining_qty, resting.remaining_qty)

                trade_id = next_trade_id_func()
                trade = Trade(
                    trade_id=trade_id,
                    buy_order_id=resting.order_id,
                    sell_order_id=incoming_order.order_id,
                    buyer_id=resting.user_id,
                    seller_id=incoming_order.user_id,
                    price=resting.price,
                    quantity=exec_qty
                )
                executed_trades.append(trade)
                trades_list.append(trade)

                # Settlement
                buyer_acc = accounts[resting.user_id]
                seller_acc = accounts[incoming_order.user_id]

                trade_price = resting.price

                buyer_acc.locked_cash -= resting.price * exec_qty
                buyer_acc.cash += (resting.price - trade_price) * exec_qty
                buyer_acc.asset += exec_qty

                seller_acc.locked_asset -= exec_qty
                seller_acc.cash += trade_price * exec_qty

                incoming_order.filled_qty += exec_qty
                incoming_order.remaining_qty -= exec_qty
                resting.filled_qty += exec_qty
                resting.remaining_qty -= exec_qty

                if resting.remaining_qty == 0:
                    resting.status = OrderStatus.FILLED
                    self.bids.pop(0)
                else:
                    resting.status = OrderStatus.PARTIALLY_FILLED

        # Status update after matching
        from mini_exchange.models import OrderType
        if incoming_order.remaining_qty == 0:
            incoming_order.status = OrderStatus.FILLED
        elif incoming_order.order_type == OrderType.IOC:
            # IOC remainder expires and is not added to book
            incoming_order.status = OrderStatus.EXPIRED
            buyer_acc = accounts[incoming_order.user_id]
            if incoming_order.side == Side.BUY:
                buyer_acc.locked_cash -= incoming_order.price * incoming_order.remaining_qty
                buyer_acc.cash += incoming_order.price * incoming_order.remaining_qty
            else:
                buyer_acc.locked_asset -= incoming_order.remaining_qty
                buyer_acc.asset += incoming_order.remaining_qty
        elif incoming_order.filled_qty > 0:
            incoming_order.status = OrderStatus.PARTIALLY_FILLED
        else:
            incoming_order.status = OrderStatus.OPEN

        return executed_trades

    def get_orderbook_dict(self) -> dict:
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
