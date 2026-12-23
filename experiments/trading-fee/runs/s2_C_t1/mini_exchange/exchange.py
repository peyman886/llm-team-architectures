"""Main exchange facade for the mini_exchange package."""

from mini_exchange.models import Side, OrderType, OrderStatus, Order, Trade, Account
from mini_exchange.orderbook import OrderBook


class MiniExchange:
    """Main exchange facade. Owns all state mutation: settles balances on
    accounts, updates order quantities and statuses, removes filled orders
    from book, assigns order_ids and trade_ids, collects trading fees."""

    def __init__(self, fee_per_unit: int = 0):
        """Initializes empty accounts dict, orders dict, trades list,
        OrderBook instance, _next_order_id=1, _next_trade_id=1.
        Validates fee_per_unit is a strict int >= 0."""
        if not isinstance(fee_per_unit, int) or isinstance(fee_per_unit, bool):
            raise ValueError("fee_per_unit must be a strict int")
        if fee_per_unit < 0:
            raise ValueError("fee_per_unit must be >= 0")
        self.fee_per_unit: int = fee_per_unit
        self.total_fees: int = 0
        self.accounts: dict[str, Account] = {}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id: int = 1
        self._next_trade_id: int = 1

    def _strict_int(self, value, name: str) -> int:
        """Validates that value is a strict int (not bool). Raises ValueError otherwise."""
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"{name} must be a strict int, got {type(value).__name__}")
        return value

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        """Validates user_id is non-empty str and not duplicate, cash and asset
        are strict int >= 0. Creates Account with locked_cash=0, locked_asset=0.
        Returns account.to_dict()."""
        # 1. user_id must be non-empty str
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        # 2. user_id must not be duplicate
        if user_id in self.accounts:
            raise ValueError(f"user_id '{user_id}' already exists")
        # 3. cash must be strict int >= 0
        self._strict_int(cash, "cash")
        if cash < 0:
            raise ValueError("cash must be >= 0")
        # 4. asset must be strict int >= 0
        self._strict_int(asset, "asset")
        if asset < 0:
            raise ValueError("asset must be >= 0")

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
        """Validates, locks funds, creates order, matches, settles, and returns result."""
        # (1) user_id must exist
        if user_id not in self.accounts:
            raise ValueError(f"user_id '{user_id}' not found")

        # (2) side and order_type must be valid
        if side not in ("BUY", "SELL"):
            raise ValueError(f"invalid side: {side}")
        if order_type not in ("LIMIT", "IOC", "FOK"):
            raise ValueError(f"invalid order_type: {order_type}")

        # (3) price must be strict int > 0
        self._strict_int(price, "price")
        if price <= 0:
            raise ValueError("price must be > 0")

        # (4) quantity must be strict int > 0
        self._strict_int(quantity, "quantity")
        if quantity <= 0:
            raise ValueError("quantity must be > 0")

        # (5) sufficient free balance
        account = self.accounts[user_id]
        side_enum = Side(side)
        order_type_enum = OrderType(order_type)

        if side_enum == Side.BUY:
            required = (price + self.fee_per_unit) * quantity
            if account.cash < required:
                raise ValueError("insufficient free balance for BUY order")
        else:
            if account.asset < quantity:
                raise ValueError("insufficient free balance for SELL order")

        # FOK pre-check: if insufficient liquidity, store EXPIRED order without locking
        if order_type_enum == OrderType.FOK:
            # Create a temporary order to query available liquidity
            temp_order = Order(
                order_id=0,  # placeholder, not used for liquidity check
                user_id=user_id,
                side=side_enum,
                order_type=order_type_enum,
                price=price,
                quantity=quantity,
                filled_qty=0,
                remaining_qty=quantity,
                status=OrderStatus.OPEN,
            )
            available = self.orderbook.get_available_liquidity(temp_order)
            if available < quantity:
                # Allocate order_id, store EXPIRED order, no funds locked, no trades
                order_id = self._next_order_id
                self._next_order_id += 1
                order = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side_enum,
                    order_type=order_type_enum,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    remaining_qty=quantity,
                    status=OrderStatus.EXPIRED,
                )
                self.orders[order_id] = order
                return {
                    "order": order.to_dict(),
                    "trades": [],
                }
            # If sufficient liquidity, fall through to normal execution below

        # Lock funds/assets
        if side_enum == Side.BUY:
            lock_amount = (price + self.fee_per_unit) * quantity
            account.cash -= lock_amount
            account.locked_cash += lock_amount
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        # Create order
        order_id = self._next_order_id
        self._next_order_id += 1

        order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side_enum,
            order_type=order_type_enum,
            price=price,
            quantity=quantity,
            filled_qty=0,
            remaining_qty=quantity,
            status=OrderStatus.OPEN,
        )
        self.orders[order_id] = order

        # Find matching orders
        matching = self.orderbook.get_matching_orders(order)

        # Settle each match
        trades_executed: list[Trade] = []
        for resting in matching:
            if order.remaining_qty <= 0:
                break

            exec_qty = min(order.remaining_qty, resting.remaining_qty)
            trade_price = resting.price  # Execution price is resting order's price

            # Determine buyer and seller
            if order.side == Side.BUY:
                buyer_order = order
                seller_order = resting
            else:
                buyer_order = resting
                seller_order = order

            buyer_account = self.accounts[buyer_order.user_id]
            seller_account = self.accounts[seller_order.user_id]

            # Settle buyer (buyer pays fee_per_unit on top of trade price)
            buyer_account.locked_cash -= (buyer_order.price + self.fee_per_unit) * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Settle seller (no fee for seller)
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Exchange collects fees
            self.total_fees += self.fee_per_unit * exec_qty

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
            trade_id = self._next_trade_id
            self._next_trade_id += 1

            trade = Trade(
                trade_id=trade_id,
                buy_order_id=buyer_order.order_id,
                sell_order_id=seller_order.order_id,
                buyer_id=buyer_order.user_id,
                seller_id=seller_order.user_id,
                price=trade_price,
                quantity=exec_qty,
            )
            self.trades.append(trade)
            trades_executed.append(trade)

        # Update incoming order status and handle post-match logic
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        elif order_type_enum == OrderType.IOC:
            # IOC: unlock remainder, set EXPIRED, never add to book
            if side_enum == Side.BUY:
                unlock_amount = (order.price + self.fee_per_unit) * order.remaining_qty
                account.locked_cash -= unlock_amount
                account.cash += unlock_amount
            else:
                unlock_amount = order.remaining_qty
                account.locked_asset -= unlock_amount
                account.asset += unlock_amount
            order.status = OrderStatus.EXPIRED
        else:
            # LIMIT: add to book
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
        """Validates, cancels order, unlocks remaining funds, returns result."""
        # Validate order_id is a strict int
        self._strict_int(order_id, "order_id")

        # (1) user_id and order_id must exist
        if user_id not in self.accounts:
            raise ValueError(f"user_id '{user_id}' not found")
        if order_id not in self.orders:
            raise ValueError(f"order_id {order_id} not found")

        order = self.orders[order_id]

        # (2) order must be owned by user_id
        if order.user_id != user_id:
            raise PermissionError(f"order {order_id} is not owned by user '{user_id}'")

        # (3) order status must be OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(
                f"order {order_id} cannot be canceled (status: {order.status.value})"
            )

        # Remove from book
        self.orderbook.remove_order(order_id)

        # Unlock remaining funds
        account = self.accounts[user_id]
        if order.side == Side.BUY:
            unlock_amount = (order.price + self.fee_per_unit) * order.remaining_qty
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
        self._strict_int(order_id, "order_id")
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
        """Returns list of trade.to_dict() for all trades in ascending trade_id order."""
        return [t.to_dict() for t in sorted(self.trades, key=lambda t: t.trade_id)]

    def get_fee_summary(self) -> dict:
        """Returns {fee_per_unit: self.fee_per_unit, total_fees: self.total_fees}."""
        return {
            "fee_per_unit": self.fee_per_unit,
            "total_fees": self.total_fees,
        }
