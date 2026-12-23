from mini_exchange.models import Side, OrderType, OrderStatus, Order, Trade, Account
from mini_exchange.orderbook import OrderBook


def _is_strict_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class MiniExchange:
    def __init__(self):
        self.accounts: dict[str, Account] = {}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id: int = 1
        self._next_trade_id: int = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        if not _is_strict_int(cash) or cash < 0:
            raise ValueError("cash must be a strict int >= 0")
        if not _is_strict_int(asset) or asset < 0:
            raise ValueError("asset must be a strict int >= 0")
        account = Account(user_id, cash, asset)
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int, quantity: int,
                    order_type: str = "LIMIT") -> dict:
        # (1) unknown user_id
        if user_id not in self.accounts:
            raise ValueError(f"User {user_id} not found")
        # (2) invalid side
        if side not in ("BUY", "SELL"):
            raise ValueError(f"Invalid side: {side}")
        # (3) invalid order_type
        if order_type not in ("LIMIT",):
            raise ValueError(f"Invalid order_type: {order_type}")
        # (4) price validation
        if not _is_strict_int(price) or price <= 0:
            raise ValueError("price must be a strict int > 0")
        # (5) quantity validation
        if not _is_strict_int(quantity) or quantity <= 0:
            raise ValueError("quantity must be a strict int > 0")

        # (6) Balance check and locking
        account = self.accounts[user_id]
        side_enum = Side.BUY if side == "BUY" else Side.SELL

        if side_enum == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient free balance for BUY order")
            # Lock funds: move from cash to locked_cash
            account.cash -= required_cash
            account.locked_cash += required_cash
        else:
            required_asset = quantity
            if account.asset < required_asset:
                raise ValueError("Insufficient free balance for SELL order")
            # Lock assets: move from asset to locked_asset
            account.asset -= required_asset
            account.locked_asset += required_asset

        order_type_enum = OrderType.LIMIT

        order = Order(
            order_id=self._next_order_id,
            user_id=user_id,
            side=side_enum,
            order_type=order_type_enum,
            price=price,
            quantity=quantity,
        )
        self._next_order_id += 1
        self.orders[order.order_id] = order

        # Match against resting orders
        matching = self.orderbook.get_matching_orders(side_enum, price)
        trades_this_call: list[Trade] = []

        for resting in matching:
            if order.remaining_qty <= 0:
                break
            exec_qty = min(order.remaining_qty, resting.remaining_qty)
            trade_price = resting.price

            # Determine buyer and seller
            if side_enum == Side.BUY:
                buy_order = order
                sell_order = resting
            else:
                buy_order = resting
                sell_order = order

            # Settle buyer
            buyer_account = self.accounts[buy_order.user_id]
            buyer_account.locked_cash -= buy_order.price * exec_qty
            buyer_account.cash += (buy_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Settle seller
            seller_account = self.accounts[sell_order.user_id]
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update order states
            buy_order.filled_qty += exec_qty
            buy_order.remaining_qty -= exec_qty
            sell_order.filled_qty += exec_qty
            sell_order.remaining_qty -= exec_qty

            # Update resting order status
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED
                self.orderbook.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED

            # Create trade
            trade = Trade(
                trade_id=self._next_trade_id,
                buy_order_id=buy_order.order_id,
                sell_order_id=sell_order.order_id,
                buyer_id=buy_order.user_id,
                seller_id=sell_order.user_id,
                price=trade_price,
                quantity=exec_qty,
            )
            self._next_trade_id += 1
            self.trades.append(trade)
            trades_this_call.append(trade)

        # Set incoming order status and add to book if needed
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
            "trades": [t.to_dict() for t in trades_this_call],
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        if user_id not in self.accounts:
            raise ValueError(f"User {user_id} not found")
        if not _is_strict_int(order_id):
            raise ValueError(f"order_id must be a strict int")
        if order_id not in self.orders:
            raise ValueError(f"Order {order_id} not found")
        order = self.orders[order_id]
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by {user_id}")
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Order {order_id} cannot be canceled (status: {order.status.value})")

        # Remove from book
        self.orderbook.remove_order(order_id)
        order.status = OrderStatus.CANCELED

        # Unlock remaining funds
        if order.side == Side.BUY:
            unlock_amount = order.price * order.remaining_qty
            account = self.accounts[user_id]
            account.locked_cash -= unlock_amount
            account.cash += unlock_amount
        else:
            unlock_amount = order.remaining_qty
            account = self.accounts[user_id]
            account.locked_asset -= unlock_amount
            account.asset += unlock_amount

        return {"order": order.to_dict()}

    def get_account(self, user_id: str) -> dict:
        if user_id not in self.accounts:
            raise ValueError(f"User {user_id} not found")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        if not _is_strict_int(order_id):
            raise ValueError(f"order_id must be a strict int")
        if order_id not in self.orders:
            raise ValueError(f"Order {order_id} not found")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_snapshot()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]
