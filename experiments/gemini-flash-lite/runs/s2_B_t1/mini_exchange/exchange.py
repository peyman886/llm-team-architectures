from typing import Dict, List, Any, Optional
from mini_exchange.models import Account, Order, Trade, Side, OrderType, OrderStatus, validate_int
from mini_exchange.orderbook import OrderBook


class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id = 1
        self._next_trade_id = 1

        # Tracking total initial balances for conservation invariants
        self._total_initial_cash = 0
        self._total_initial_asset = 0

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validation
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        validate_int(cash, 0)
        validate_int(asset, 0)

        account = Account(user_id=user_id, cash=cash, locked_cash=0, asset=asset, locked_asset=0)
        self.accounts[user_id] = account
        self._total_initial_cash += cash
        self._total_initial_asset += asset

        return account.to_dict()

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        validate_int(order_id, 1, allow_zero=False)
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation precedence:
        # (1) unknown user_id -> ValueError
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # (2) invalid side or order_type -> ValueError
        if side not in {Side.BUY.value, Side.SELL.value}:
            raise ValueError(f"Invalid side: {side}")
        if order_type not in {OrderType.LIMIT.value, OrderType.IOC.value, OrderType.FOK.value}:
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0 -> ValueError
        validate_int(price, 0, allow_zero=False)
        validate_int(quantity, 0, allow_zero=False)

        account = self.accounts[user_id]

        # (4) insufficient free balance -> ValueError
        if side == Side.BUY.value:
            cost = price * quantity
            if account.cash < cost:
                raise ValueError(f"Insufficient cash: have {account.cash}, need {cost}")
        else:
            if account.asset < quantity:
                raise ValueError(f"Insufficient asset: have {account.asset}, need {quantity}")

        # FOK pre-check: compute available compatible liquidity before locking/executing
        if order_type == OrderType.FOK.value:
            available_qty = 0
            if side == Side.BUY.value:
                for price_level in sorted(self.orderbook.asks_by_price.keys()):
                    if price_level > price:
                        break
                    for resting_order in self.orderbook.asks_by_price[price_level]:
                        available_qty += resting_order.remaining_qty
            else:
                for price_level in sorted(self.orderbook.bids_by_price.keys(), reverse=True):
                    if price_level < price:
                        break
                    for resting_order in self.orderbook.bids_by_price[price_level]:
                        available_qty += resting_order.remaining_qty

            if available_qty < quantity:
                # FOK fail: zero trades, no balances changed, store order as EXPIRED
                order_id = self._next_order_id
                self._next_order_id += 1
                order = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side,
                    order_type=order_type,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    status=OrderStatus.EXPIRED.value
                )
                self.orders[order.order_id] = order
                return {
                    "order": order.to_dict(),
                    "trades": []
                }

        # Locking balances before matching/acceptance
        if side == Side.BUY.value:
            cost = price * quantity
            account.cash -= cost
            account.locked_cash += cost
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        # Create incoming order
        order_id = self._next_order_id
        order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity,
            filled_qty=0,
            status=OrderStatus.OPEN.value
        )

        executed_trades = []

        # Matching loop
        while order.remaining_qty > 0:
            if side == Side.BUY.value:
                resting = self.orderbook.get_best_ask()
                if not resting or resting.price > order.price:
                    break
            else:
                resting = self.orderbook.get_best_bid()
                if not resting or resting.price < order.price:
                    break

            # Execute trade against resting order
            exec_qty = min(order.remaining_qty, resting.remaining_qty)
            trade_price = resting.price

            buyer_id = order.user_id if side == Side.BUY.value else resting.user_id
            seller_id = resting.user_id if side == Side.BUY.value else order.user_id
            buy_order = order if side == Side.BUY.value else resting
            sell_order = resting if side == Side.BUY.value else order

            # Settlement per match
            buyer_acc = self.accounts[buyer_id]
            seller_acc = self.accounts[seller_id]

            buyer_acc.locked_cash -= buy_order.price * exec_qty
            buyer_acc.cash += (buy_order.price - trade_price) * exec_qty
            buyer_acc.asset += exec_qty

            seller_acc.locked_asset -= exec_qty
            seller_acc.cash += trade_price * exec_qty

            # Update orders
            buy_order.filled_qty += exec_qty
            buy_order.remaining_qty = buy_order.quantity - buy_order.filled_qty
            sell_order.filled_qty += exec_qty
            sell_order.remaining_qty = sell_order.quantity - sell_order.filled_qty

            # Update resting order status and book if needed
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED.value
                self.orderbook.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED.value

            trade_id = self._next_trade_id
            self._next_trade_id += 1

            trade = Trade(
                trade_id=trade_id,
                buy_order_id=buy_order.order_id,
                sell_order_id=sell_order.order_id,
                buyer_id=buyer_id,
                seller_id=seller_id,
                price=trade_price,
                quantity=exec_qty
            )
            self.trades.append(trade)
            executed_trades.append(trade.to_dict())

        # Finalize incoming order status and book placement
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED.value
        else:
            if order_type == OrderType.IOC.value or order_type == OrderType.FOK.value:
                # IOC / FOK remainder handling: unlock remaining and set EXPIRED, do not add to book
                order.status = OrderStatus.EXPIRED.value
                if order.side == Side.BUY.value:
                    unlock_cash = order.price * order.remaining_qty
                    account.locked_cash -= unlock_cash
                    account.cash += unlock_cash
                else:
                    unlock_asset = order.remaining_qty
                    account.locked_asset -= unlock_asset
                    account.asset += unlock_asset
            else:
                if order.filled_qty == 0:
                    order.status = OrderStatus.OPEN.value
                else:
                    order.status = OrderStatus.PARTIALLY_FILLED.value
                self.orderbook.add_order(order)

        self.orders[order.order_id] = order
        self._next_order_id += 1

        return {
            "order": order.to_dict(),
            "trades": executed_trades
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation precedence:
        # (1) unknown/invalid user_id or order_id -> ValueError
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        validate_int(order_id, 1, allow_zero=False)
        if order_id not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")

        order = self.orders[order_id]

        # (2) order not owned by user_id -> PermissionError
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by user {user_id}")

        # (3) order status not "OPEN" or "PARTIALLY_FILLED" -> ValueError (includes EXPIRED, FILLED, CANCELED)
        if order.status not in {OrderStatus.OPEN.value, OrderStatus.PARTIALLY_FILLED.value}:
            raise ValueError(f"Order {order_id} cannot be canceled with status {order.status}")

        # Remove from book
        self.orderbook.remove_order(order_id)

        # Unlock remaining funds
        account = self.accounts[user_id]
        if order.side == Side.BUY.value:
            unlock_cash = order.price * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            unlock_asset = order.remaining_qty
            account.locked_asset -= unlock_asset
            account.asset += unlock_asset

        order.status = OrderStatus.CANCELED.value

        return {
            "order": order.to_dict()
        }
