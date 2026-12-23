from .models import Side, OrderType, OrderStatus, Order, Trade, Account
from .orderbook import OrderBook


def _is_strict_int(value) -> bool:
    """Check that value is a strict int (not bool, not float)."""
    return isinstance(value, int) and not isinstance(value, bool)


class MiniExchange:
    def __init__(self):
        self.accounts: dict[str, Account] = {}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.orderbook = OrderBook()
        self.next_order_id: int = 1
        self.next_trade_id: int = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validate user_id
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account '{user_id}' already exists")

        # Validate cash
        if not _is_strict_int(cash):
            raise ValueError("cash must be a strict int")
        if cash < 0:
            raise ValueError("cash must be >= 0")

        # Validate asset
        if not _is_strict_int(asset):
            raise ValueError("asset must be a strict int")
        if asset < 0:
            raise ValueError("asset must be >= 0")

        account = Account(
            user_id=user_id,
            cash=cash,
            locked_cash=0,
            asset=asset,
            locked_asset=0,
        )
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation (1): unknown user_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # Validation (2): invalid side or order_type
        if side not in ("BUY", "SELL"):
            raise ValueError(f"Invalid side: {side}")
        if order_type not in ("LIMIT", "IOC", "FOK"):
            raise ValueError(f"Invalid order_type: {order_type}")

        # Validation (3): price or quantity not strict int or <= 0
        if not _is_strict_int(price):
            raise ValueError("price must be a strict int")
        if price <= 0:
            raise ValueError("price must be > 0")
        if not _is_strict_int(quantity):
            raise ValueError("quantity must be a strict int")
        if quantity <= 0:
            raise ValueError("quantity must be > 0")

        account = self.accounts[user_id]
        side_enum = Side(side)
        order_type_enum = OrderType(order_type)

        # Validation (4): insufficient free balance
        if side_enum == Side.BUY:
            required = price * quantity
            if account.cash < required:
                raise ValueError("Insufficient cash balance")
        else:
            if account.asset < quantity:
                raise ValueError("Insufficient asset balance")

        # FOK: check available liquidity before locking or executing anything
        if order_type_enum == OrderType.FOK:
            available_qty = self.orderbook.get_available_liquidity(side, price)
            if available_qty < quantity:
                # Allocate order_id, store as EXPIRED, no fund locking, no trades
                order = Order(
                    order_id=self.next_order_id,
                    user_id=user_id,
                    side=side_enum,
                    order_type=order_type_enum,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    remaining_qty=quantity,
                    status=OrderStatus.EXPIRED,
                )
                self.next_order_id += 1
                self.orders[order.order_id] = order
                return {
                    "order": order.to_dict(),
                    "trades": [],
                }

        # Lock funds (for LIMIT, IOC, and FOK with sufficient liquidity)
        if side_enum == Side.BUY:
            account.cash -= price * quantity
            account.locked_cash += price * quantity
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        # Create order
        order = Order(
            order_id=self.next_order_id,
            user_id=user_id,
            side=side_enum,
            order_type=order_type_enum,
            price=price,
            quantity=quantity,
            filled_qty=0,
            remaining_qty=quantity,
            status=OrderStatus.OPEN,
        )
        self.next_order_id += 1
        self.orders[order.order_id] = order

        # Match against orderbook
        trades_executed = []
        matching_orders = self.orderbook.get_matching_orders(side, price)

        for resting_order in matching_orders:
            if order.remaining_qty == 0:
                break

            exec_qty = min(order.remaining_qty, resting_order.remaining_qty)
            trade_price = resting_order.price  # Execution price is resting order's price

            # Determine buyer and seller
            if side_enum == Side.BUY:
                # Incoming is buyer, resting is seller
                buy_order = order
                sell_order = resting_order
            else:
                # Incoming is seller, resting is buyer
                buy_order = resting_order
                sell_order = order

            buyer_account = self.accounts[buy_order.user_id]
            seller_account = self.accounts[sell_order.user_id]

            # Settle buyer
            buyer_account.locked_cash -= buy_order.price * exec_qty
            buyer_account.cash += (buy_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Settle seller
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update orders
            buy_order.filled_qty += exec_qty
            buy_order.remaining_qty -= exec_qty
            sell_order.filled_qty += exec_qty
            sell_order.remaining_qty -= exec_qty

            # Update resting order status
            if sell_order.remaining_qty == 0:
                sell_order.status = OrderStatus.FILLED
                self.orderbook.remove_order(sell_order.order_id)
            else:
                sell_order.status = OrderStatus.PARTIALLY_FILLED

            # Create trade record
            trade = Trade(
                trade_id=self.next_trade_id,
                buy_order_id=buy_order.order_id,
                sell_order_id=sell_order.order_id,
                buyer_id=buy_order.user_id,
                seller_id=sell_order.user_id,
                price=trade_price,
                quantity=exec_qty,
            )
            self.next_trade_id += 1
            self.trades.append(trade)
            trades_executed.append(trade)

        # Post-matching behavior depends on order type
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        elif order_type_enum == OrderType.IOC:
            # IOC: unlock remaining funds, set EXPIRED, do NOT add to book
            if side_enum == Side.BUY:
                unlock_amount = order.price * order.remaining_qty
                account.locked_cash -= unlock_amount
                account.cash += unlock_amount
            else:
                unlock_amount = order.remaining_qty
                account.locked_asset -= unlock_amount
                account.asset += unlock_amount
            order.status = OrderStatus.EXPIRED
        elif order_type_enum == OrderType.FOK:
            # FOK with sufficient liquidity should always fully fill
            # This case shouldn't normally happen, but handle defensively
            if side_enum == Side.BUY:
                unlock_amount = order.price * order.remaining_qty
                account.locked_cash -= unlock_amount
                account.cash += unlock_amount
            else:
                unlock_amount = order.remaining_qty
                account.locked_asset -= unlock_amount
                account.asset += unlock_amount
            order.status = OrderStatus.EXPIRED
        else:
            # LIMIT: add remainder to book
            if order.filled_qty > 0:
                order.status = OrderStatus.PARTIALLY_FILLED
            else:
                order.status = OrderStatus.OPEN
            self.orderbook.add_order(order)

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in trades_executed],
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation (1): unknown/invalid user_id -> ValueError
        if not isinstance(user_id, str) or not user_id:
            raise ValueError(f"Invalid user_id: {user_id}")
        if user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # Validation (1 continued): unknown/invalid order_id -> ValueError
        if not _is_strict_int(order_id):
            raise ValueError(f"Invalid order_id: {order_id}")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self.orders[order_id]

        # Validation (2): order not owned by user_id -> PermissionError
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by {user_id}")

        # Validation (3): order status not OPEN or PARTIALLY_FILLED -> ValueError
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Cannot cancel order with status {order.status.value}")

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

        # Update status
        order.status = OrderStatus.CANCELED

        return {"order": order.to_dict()}

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        if not _is_strict_int(order_id):
            raise ValueError("order_id must be a strict int")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]
