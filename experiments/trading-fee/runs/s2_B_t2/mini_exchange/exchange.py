import copy
from .models import Side, OrderType, OrderStatus, Order, Trade, Account
from .orderbook import OrderBook


def _strict_int(value) -> bool:
    """Check that value is a strict int (not bool, not float)."""
    return isinstance(value, int) and not isinstance(value, bool)


class MiniExchange:
    def __init__(self, fee_per_unit: int = 0):
        if not _strict_int(fee_per_unit):
            raise ValueError("fee_per_unit must be a strict int")
        if fee_per_unit < 0:
            raise ValueError("fee_per_unit must be >= 0")
        self._fee_per_unit = fee_per_unit
        self._total_fees = 0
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
        if not _strict_int(cash):
            raise ValueError("cash must be a strict int")
        if cash < 0:
            raise ValueError("cash must be >= 0")

        # Validate asset
        if not _strict_int(asset):
            raise ValueError("asset must be a strict int")
        if asset < 0:
            raise ValueError("asset must be >= 0")

        # All validations passed, mutate state
        account = Account(user_id, cash, asset)
        self._accounts[user_id] = account
        return copy.deepcopy(account.to_dict())

    def place_order(self, user_id: str, side: str, price: int, quantity: int,
                    order_type: str = "LIMIT") -> dict:
        # (1) unknown user_id
        if not isinstance(user_id, str) or user_id not in self._accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # (2) invalid side or order_type
        try:
            side_enum = Side(side)
        except (ValueError, KeyError):
            raise ValueError(f"Invalid side: {side}")

        try:
            order_type_enum = OrderType(order_type)
        except (ValueError, KeyError):
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0
        if not _strict_int(price):
            raise ValueError("price must be a strict int")
        if price <= 0:
            raise ValueError("price must be > 0")
        if not _strict_int(quantity):
            raise ValueError("quantity must be a strict int")
        if quantity <= 0:
            raise ValueError("quantity must be > 0")

        # (4) insufficient free balance
        account = self._accounts[user_id]
        if side_enum == Side.BUY:
            required = (price + self._fee_per_unit) * quantity
            if account.cash < required:
                raise ValueError("Insufficient cash balance")
        else:
            if account.asset < quantity:
                raise ValueError("Insufficient asset balance")

        # All validations passed, mutate state

        # FOK: check available liquidity BEFORE locking funds
        if order_type_enum == OrderType.FOK:
            available = self._get_available_liquidity(side_enum, price)
            if available < quantity:
                # Not enough liquidity — allocate order_id, store as EXPIRED, no trades
                order_id = self._next_order_id
                self._next_order_id += 1
                order = Order(order_id, user_id, side_enum, order_type_enum, price, quantity)
                order.status = OrderStatus.EXPIRED
                self._orders[order_id] = order
                return {
                    "order": copy.deepcopy(order.to_dict()),
                    "trades": [],
                }

        order_id = self._next_order_id
        self._next_order_id += 1

        order = Order(order_id, user_id, side_enum, order_type_enum, price, quantity)

        # Lock funds
        if side_enum == Side.BUY:
            lock_amount = (price + self._fee_per_unit) * quantity
            account.cash -= lock_amount
            account.locked_cash += lock_amount
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        self._orders[order_id] = order

        # Match against the book
        trades = self._match_order(order)

        # Set final status and add to book if needed
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        elif order_type_enum == OrderType.IOC:
            # IOC: unlock remainder, set EXPIRED, never add to book
            self._unlock_remainder(order)
            order.status = OrderStatus.EXPIRED
        else:
            # LIMIT: add to book
            if order.filled_qty == 0:
                order.status = OrderStatus.OPEN
            else:
                order.status = OrderStatus.PARTIALLY_FILLED
            self._orderbook.add_order(order)

        return {
            "order": copy.deepcopy(order.to_dict()),
            "trades": [copy.deepcopy(t.to_dict()) for t in trades],
        }

    def _get_available_liquidity(self, side: Side, price: int) -> int:
        """Compute total available resting liquidity for a potential match."""
        if side == Side.BUY:
            # Match resting SELLs where sell.price <= buy.price
            candidates = [o for o in self._orderbook.asks if o.price <= price]
            return sum(o.remaining_qty for o in candidates)
        else:
            # Match resting BUYs where buy.price >= sell.price
            candidates = [o for o in self._orderbook.bids if o.price >= price]
            return sum(o.remaining_qty for o in candidates)

    def _unlock_remainder(self, order: Order):
        """Unlock remaining locked funds for an order."""
        account = self._accounts[order.user_id]
        if order.side == Side.BUY:
            unlock_cash = (order.price + self._fee_per_unit) * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            account.locked_asset -= order.remaining_qty
            account.asset += order.remaining_qty

    def _match_order(self, incoming: Order) -> list[Trade]:
        """Match the incoming order against the book. Returns list of trades."""
        trades = []
        incoming_account = self._accounts[incoming.user_id]

        while incoming.remaining_qty > 0:
            matches = self._orderbook.get_matching_orders(incoming)
            if not matches:
                break

            resting = matches[0]

            # Skip if resting order has no remaining quantity
            if resting.remaining_qty <= 0:
                self._orderbook.remove_order(resting)
                continue

            # Check if this resting order still matches
            if incoming.side == Side.BUY:
                if resting.price > incoming.price:
                    break
            else:
                if resting.price < incoming.price:
                    break

            exec_qty = min(incoming.remaining_qty, resting.remaining_qty)

            # Safety check: if exec_qty is 0, we'd loop forever
            if exec_qty <= 0:
                break

            trade_price = resting.price  # Execution price is the resting order's price

            resting_account = self._accounts[resting.user_id]

            # Determine buyer and seller
            if incoming.side == Side.BUY:
                buyer_order = incoming
                seller_order = resting
                buyer_account = incoming_account
                seller_account = resting_account
            else:
                buyer_order = resting
                seller_order = incoming
                buyer_account = resting_account
                seller_account = incoming_account

            # Settle for buyer (buyer pays fee on top of price)
            buyer_account.locked_cash -= (buyer_order.price + self._fee_per_unit) * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Settle for seller (unchanged)
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Collect fees
            self._total_fees += self._fee_per_unit * exec_qty

            # Update order states
            buyer_order.filled_qty += exec_qty
            buyer_order.remaining_qty -= exec_qty
            seller_order.filled_qty += exec_qty
            seller_order.remaining_qty -= exec_qty

            # Update resting order status
            if seller_order.remaining_qty == 0:
                seller_order.status = OrderStatus.FILLED
                self._orderbook.remove_order(seller_order)
            else:
                seller_order.status = OrderStatus.PARTIALLY_FILLED

            # Record trade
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

        # Validate order_id is a strict int and positive
        if not _strict_int(order_id):
            raise ValueError("order_id must be a strict int")
        if order_id <= 0:
            raise ValueError("order_id must be positive")
        if order_id not in self._orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self._orders[order_id]

        # (2) order not owned by user_id
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by user {user_id}")

        # (3) order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Order {order_id} cannot be canceled (status: {order.status.value})")

        # All validations passed, mutate state
        account = self._accounts[user_id]

        # Remove from book
        self._orderbook.remove_order(order)

        # Unlock remaining funds
        if order.side == Side.BUY:
            unlock_cash = (order.price + self._fee_per_unit) * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            account.locked_asset -= order.remaining_qty
            account.asset += order.remaining_qty

        order.status = OrderStatus.CANCELED

        return {
            "order": copy.deepcopy(order.to_dict()),
        }

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self._accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        return copy.deepcopy(self._accounts[user_id].to_dict())

    def get_order(self, order_id: int) -> dict:
        if not _strict_int(order_id):
            raise ValueError("order_id must be a strict int")
        if order_id not in self._orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return copy.deepcopy(self._orders[order_id].to_dict())

    def get_orderbook(self) -> dict:
        return {
            "bids": self._orderbook.get_bids_dict(),
            "asks": self._orderbook.get_asks_dict(),
        }

    def get_trades(self) -> list[dict]:
        return [copy.deepcopy(t.to_dict()) for t in self._trades]

    def get_fee_summary(self) -> dict:
        return {
            "fee_per_unit": self._fee_per_unit,
            "total_fees": self._total_fees,
        }
