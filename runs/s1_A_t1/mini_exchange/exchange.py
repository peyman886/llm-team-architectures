import copy
from .models import Side, OrderType, OrderStatus, Order, Trade, Account
from .orderbook import OrderBook


def _validate_strict_int(value, name="value"):
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} must be a strict int, got {type(value).__name__}")
    return value


class MiniExchange:
    def __init__(self):
        self._accounts: dict[str, Account] = {}
        self._orders: dict[int, Order] = {}
        self._trades: list[Trade] = []
        self._orderbook = OrderBook()
        self._next_order_id = 1
        self._next_trade_id = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validate user_id
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self._accounts:
            raise ValueError(f"Account already exists for user_id: {user_id}")

        # Validate cash
        _validate_strict_int(cash, "cash")
        if cash < 0:
            raise ValueError("cash must be >= 0")

        # Validate asset
        _validate_strict_int(asset, "asset")
        if asset < 0:
            raise ValueError("asset must be >= 0")

        account = Account(user_id=user_id, cash=cash, asset=asset)
        self._accounts[user_id] = account

        return self._account_to_dict(account)

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # (1) unknown user_id
        if not isinstance(user_id, str) or user_id not in self._accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # (2) invalid side or order_type
        try:
            side_enum = Side(side)
        except ValueError:
            raise ValueError(f"Invalid side: {side}")

        try:
            order_type_enum = OrderType(order_type)
        except ValueError:
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0
        _validate_strict_int(price, "price")
        if price <= 0:
            raise ValueError("price must be > 0")

        _validate_strict_int(quantity, "quantity")
        if quantity <= 0:
            raise ValueError("quantity must be > 0")

        account = self._accounts[user_id]

        # (4) insufficient free balance
        if side_enum == Side.BUY:
            required = price * quantity
            if account.cash < required:
                raise ValueError("Insufficient free balance")
            # Lock funds
            account.cash -= required
            account.locked_cash += required
        else:
            if account.asset < quantity:
                raise ValueError("Insufficient free balance")
            # Lock asset
            account.asset -= quantity
            account.locked_asset += quantity

        # Create order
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
        self._orders[order.order_id] = order

        # Match against resting orders
        trades = self._match_order(order)

        # Determine final status and add to book if needed
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        else:
            if order.filled_qty == 0:
                order.status = OrderStatus.OPEN
            else:
                order.status = OrderStatus.PARTIALLY_FILLED
            self._orderbook.add_order(order)

        return {
            "order": self._order_to_dict(order),
            "trades": [self._trade_to_dict(t) for t in trades],
        }

    def _match_order(self, incoming: Order) -> list[Trade]:
        trades = []
        matches = self._orderbook.get_matching_orders(incoming)

        for resting in matches:
            if incoming.remaining_qty == 0:
                break

            exec_qty = min(incoming.remaining_qty, resting.remaining_qty)

            # Determine buyer and seller
            if incoming.side == Side.BUY:
                buyer_order = incoming
                seller_order = resting
            else:
                buyer_order = resting
                seller_order = incoming

            trade_price = resting.price

            # Settle buyer
            buyer_account = self._accounts[buyer_order.user_id]
            buyer_account.locked_cash -= buyer_order.price * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Settle seller
            seller_account = self._accounts[seller_order.user_id]
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update orders
            incoming.filled_qty += exec_qty
            incoming.remaining_qty -= exec_qty
            resting.filled_qty += exec_qty
            resting.remaining_qty -= exec_qty

            # Update resting order status
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED
                self._orderbook.remove_order(resting)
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
            self._trades.append(trade)
            trades.append(trade)

        return trades

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # (1) unknown/invalid user_id or order_id
        if not isinstance(user_id, str) or user_id not in self._accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        _validate_strict_int(order_id, "order_id")
        if order_id not in self._orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self._orders[order_id]

        # (2) order not owned by user_id
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by user {user_id}")

        # (3) order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Cannot cancel order with status {order.status.value}")

        # Remove from book
        self._orderbook.remove_order(order)

        # Unlock remaining funds
        account = self._accounts[user_id]
        if order.side == Side.BUY:
            unlock_cash = order.price * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            account.locked_asset -= order.remaining_qty
            account.asset += order.remaining_qty

        # Update status
        order.status = OrderStatus.CANCELED

        return {"order": self._order_to_dict(order)}

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self._accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        return self._account_to_dict(self._accounts[user_id])

    def get_order(self, order_id: int) -> dict:
        _validate_strict_int(order_id, "order_id")
        if order_id not in self._orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self._order_to_dict(self._orders[order_id])

    def get_orderbook(self) -> dict:
        return {
            "bids": self._orderbook.get_bids_snapshot(),
            "asks": self._orderbook.get_asks_snapshot(),
        }

    def get_trades(self) -> list[dict]:
        return [self._trade_to_dict(t) for t in self._trades]

    def _account_to_dict(self, account: Account) -> dict:
        return {
            "user_id": account.user_id,
            "cash": account.cash,
            "locked_cash": account.locked_cash,
            "asset": account.asset,
            "locked_asset": account.locked_asset,
        }

    def _order_to_dict(self, order: Order) -> dict:
        return {
            "order_id": order.order_id,
            "user_id": order.user_id,
            "side": order.side.value,
            "order_type": order.order_type.value,
            "price": order.price,
            "quantity": order.quantity,
            "filled_qty": order.filled_qty,
            "remaining_qty": order.remaining_qty,
            "status": order.status.value,
        }

    def _trade_to_dict(self, trade: Trade) -> dict:
        return {
            "trade_id": trade.trade_id,
            "buy_order_id": trade.buy_order_id,
            "sell_order_id": trade.sell_order_id,
            "buyer_id": trade.buyer_id,
            "seller_id": trade.seller_id,
            "price": trade.price,
            "quantity": trade.quantity,
        }
