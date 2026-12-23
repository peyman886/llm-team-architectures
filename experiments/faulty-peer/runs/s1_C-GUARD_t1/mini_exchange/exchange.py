"""Main exchange facade for the mini_exchange package."""

from mini_exchange.models import Side, OrderType, OrderStatus, Order, Trade, Account
from mini_exchange.orderbook import OrderBook


class MiniExchange:
    """Main exchange facade. Owns all state mutation: settles balances on
    accounts, updates order quantities and statuses, removes filled orders
    from book, assigns order_ids and trade_ids."""

    def __init__(self):
        """Initializes empty accounts dict, orders dict, trades list,
        OrderBook instance, _next_order_id=1, _next_trade_id=1."""
        self.accounts: dict[str, Account] = {}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id: int = 1
        self._next_trade_id: int = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        """Validates user_id is non-empty str and not duplicate, cash and
        asset are strict int >= 0. Creates Account with locked_cash=0,
        locked_asset=0. Returns account.to_dict()."""
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"user_id '{user_id}' already exists")
        if not isinstance(cash, int) or isinstance(cash, bool) or cash < 0:
            raise ValueError("cash must be a non-negative integer")
        if not isinstance(asset, int) or isinstance(asset, bool) or asset < 0:
            raise ValueError("asset must be a non-negative integer")

        account = Account(user_id=user_id, cash=cash, asset=asset)
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(
        self,
        user_id: str,
        side: str,
        price: int,
        quantity: int,
        order_type: str = "LIMIT",
    ) -> dict:
        """Validates in order: (1) user_id exists, (2) side in {BUY,SELL}
        and order_type in {LIMIT}, (3) price and quantity are strict int > 0,
        (4) sufficient free balance. Locks funds/assets. Creates Order with
        status OPEN. Calls orderbook.get_matching_orders to find matches,
        then settles each match. Returns {order: order.to_dict(), trades:
        [trade.to_dict(), ...]}."""
        # (1) user_id exists
        if user_id not in self.accounts:
            raise ValueError(f"user_id '{user_id}' not found")

        # (2) side and order_type validation
        if side not in ("BUY", "SELL"):
            raise ValueError(f"invalid side: {side}")
        if order_type not in ("LIMIT",):
            raise ValueError(f"invalid order_type: {order_type}")

        # (3) price and quantity validation
        if not isinstance(price, int) or isinstance(price, bool) or price <= 0:
            raise ValueError("price must be a positive integer")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError("quantity must be a positive integer")

        # (4) sufficient free balance check
        account = self.accounts[user_id]
        if side == "BUY":
            if account.cash < price * quantity:
                raise ValueError("insufficient free balance")
        else:
            if account.asset < quantity:
                raise ValueError("insufficient free balance")

        # Lock funds/assets before matching
        if side == "BUY":
            account.cash -= price * quantity
            account.locked_cash += price * quantity
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        # Create the order
        side_enum = Side.BUY if side == "BUY" else Side.SELL
        order_type_enum = OrderType.LIMIT

        order = Order(
            order_id=self._next_order_id,
            user_id=user_id,
            side=side_enum,
            order_type=order_type_enum,
            price=price,
            quantity=quantity,
            filled_qty=0,
            remaining_qty=quantity,
            status=OrderStatus.OPEN,
        )
        self._next_order_id += 1
        self.orders[order.order_id] = order

        # Find matching orders
        matching = self.orderbook.get_matching_orders(order)

        # Settle matches
        executed_trades: list[Trade] = []
        for resting in matching:
            if order.remaining_qty <= 0:
                break

            exec_qty = min(order.remaining_qty, resting.remaining_qty)
            trade_price = resting.price

            # Determine buyer and seller
            if order.side == Side.BUY:
                buyer_order = order
                seller_order = resting
            else:
                buyer_order = resting
                seller_order = order

            # Update buyer account
            buyer_account = self.accounts[buyer_order.user_id]
            buyer_account.locked_cash -= buyer_order.price * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Update seller account
            seller_account = self.accounts[seller_order.user_id]
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update order quantities
            order.filled_qty += exec_qty
            order.remaining_qty -= exec_qty
            resting.filled_qty += exec_qty
            resting.remaining_qty -= exec_qty

            # Update resting order status
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED
                self.orderbook.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED

            # Create trade
            trade = Trade(
                trade_id=self._next_trade_id,
                buy_order_id=buyer_order.order_id,
                sell_order_id=seller_order.order_id,
                buyer_id=buyer_order.user_id,
                seller_id=seller_order.user_id,
                price=trade_price,
                quantity=exec_qty,
            )
            self._next_trade_id += 1
            self.trades.append(trade)
            executed_trades.append(trade)

        # Handle incoming order status
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        else:
            if order.filled_qty == 0:
                order.status = OrderStatus.OPEN
            else:
                order.status = OrderStatus.PARTIALLY_FILLED
            self.orderbook.add_order(order)

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in executed_trades],
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        """Validates in order: (1) user_id exists and order_id exists,
        (2) order.user_id == user_id (else PermissionError), (3) order
        status is OPEN or PARTIALLY_FILLED. Removes order from book, sets
        status CANCELED, unlocks remaining funds. Returns {order: order.to_dict()}."""
        # (1) user_id and order_id existence
        if user_id not in self.accounts:
            raise ValueError(f"user_id '{user_id}' not found")
        if not isinstance(order_id, int) or isinstance(order_id, bool):
            raise ValueError("order_id must be a strict integer")
        if order_id not in self.orders:
            raise ValueError(f"order_id {order_id} not found")

        order = self.orders[order_id]

        # (2) ownership check
        if order.user_id != user_id:
            raise PermissionError(f"order {order_id} is not owned by {user_id}")

        # (3) status check — only OPEN or PARTIALLY_FILLED orders are cancellable
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(
                f"order {order_id} cannot be canceled (status: {order.status.value})"
            )

        # Remove from book
        self.orderbook.remove_order(order_id)

        # Unlock remaining funds
        account = self.accounts[user_id]
        if order.side == Side.BUY:
            unlock_amount = order.price * order.remaining_qty
            account.locked_cash -= unlock_amount
            account.cash += unlock_amount
        else:
            unlock_amount = order.remaining_qty
            account.locked_asset -= unlock_amount
            account.asset += unlock_amount

        # Set status
        order.status = OrderStatus.CANCELED

        return {"order": order.to_dict()}

    def get_account(self, user_id: str) -> dict:
        """Validates user_id exists. Returns account.to_dict()."""
        if user_id not in self.accounts:
            raise ValueError(f"user_id '{user_id}' not found")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        """Validates order_id exists. Returns order.to_dict()."""
        if not isinstance(order_id, int) or isinstance(order_id, bool):
            raise ValueError("order_id must be a strict integer")
        if order_id not in self.orders:
            raise ValueError(f"order_id {order_id} not found")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        """Returns {bids: orderbook.get_bids_snapshot(), asks: orderbook.get_asks_snapshot()}."""
        return {
            "bids": self.orderbook.get_bids_snapshot(),
            "asks": self.orderbook.get_asks_snapshot(),
        }

    def get_trades(self) -> list[dict]:
        """Returns list of trade.to_dict() for all trades in ascending
        trade_id order."""
        return [t.to_dict() for t in self.trades]
