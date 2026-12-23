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
        self._order_book = OrderBook()
        self._next_order_id = 1
        self._next_trade_id = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validate user_id
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self._accounts:
            raise ValueError(f"Account {user_id} already exists")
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

        account = Account(user_id, cash, asset)
        self._accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int,
                    quantity: int, order_type: str = "LIMIT") -> dict:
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

        account = self._accounts[user_id]

        # (4) insufficient free balance
        if side_enum == Side.BUY:
            required = (price + self._fee_per_unit) * quantity
            if account.cash < required:
                raise ValueError("Insufficient cash balance")
        else:
            if account.asset < quantity:
                raise ValueError("Insufficient asset balance")

        # For FOK: check available liquidity before locking funds
        if order_type_enum == OrderType.FOK:
            available = self._get_available_liquidity(side_enum, price)
            if available < quantity:
                # Allocate order_id, store as EXPIRED, no trades, no lock
                order = Order(
                    order_id=self._next_order_id,
                    user_id=user_id,
                    side=side_enum,
                    order_type=order_type_enum,
                    price=price,
                    quantity=quantity,
                )
                self._next_order_id += 1
                order.status = OrderStatus.EXPIRED
                self._orders[order.order_id] = order
                return {
                    "order": order.to_dict(),
                    "trades": [],
                }

        # Lock funds
        if side_enum == Side.BUY:
            required = (price + self._fee_per_unit) * quantity
            account.cash -= required
            account.locked_cash += required
        else:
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
        )
        self._next_order_id += 1
        self._orders[order.order_id] = order

        # Match
        trades = self._match_order(order)

        # Handle post-match logic based on order type
        if order_type_enum == OrderType.LIMIT:
            if order.remaining_qty > 0:
                if order.filled_qty == 0:
                    order.status = OrderStatus.OPEN
                else:
                    order.status = OrderStatus.PARTIALLY_FILLED
                self._order_book.add(order)
            else:
                order.status = OrderStatus.FILLED
        elif order_type_enum == OrderType.IOC:
            if order.remaining_qty == 0:
                order.status = OrderStatus.FILLED
            else:
                # Unlock remaining funds
                if order.side == Side.BUY:
                    unlock_cash = (order.price + self._fee_per_unit) * order.remaining_qty
                    account.locked_cash -= unlock_cash
                    account.cash += unlock_cash
                else:
                    account.locked_asset -= order.remaining_qty
                    account.asset += order.remaining_qty
                order.status = OrderStatus.EXPIRED
        elif order_type_enum == OrderType.FOK:
            # FOK should be fully filled at this point
            order.status = OrderStatus.FILLED

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in trades],
        }

    def _get_available_liquidity(self, side: Side, price: int) -> int:
        """Compute total available compatible resting liquidity for FOK check."""
        if side == Side.BUY:
            # Match resting asks where ask.price <= incoming.price
            return sum(o.remaining_qty for o in self._order_book.asks if o.price <= price)
        else:
            # Match resting bids where bid.price >= incoming.price
            return sum(o.remaining_qty for o in self._order_book.bids if o.price >= price)

    def _match_order(self, incoming: Order) -> list[Trade]:
        trades = []
        matches = self._order_book.get_matching_orders(incoming)

        for resting in matches:
            if incoming.remaining_qty <= 0:
                break

            exec_qty = min(incoming.remaining_qty, resting.remaining_qty)
            trade_price = resting.price  # maker's price

            # Determine buyer and seller
            if incoming.side == Side.BUY:
                buyer_order = incoming
                seller_order = resting
            else:
                buyer_order = resting
                seller_order = incoming

            # Settlement for buyer
            buyer_account = self._accounts[buyer_order.user_id]
            buyer_account.locked_cash -= (buyer_order.price + self._fee_per_unit) * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Settlement for seller
            seller_account = self._accounts[seller_order.user_id]
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Exchange collects fees
            self._total_fees += self._fee_per_unit * exec_qty

            # Update order states
            buyer_order.filled_qty += exec_qty
            buyer_order.remaining_qty -= exec_qty
            seller_order.filled_qty += exec_qty
            seller_order.remaining_qty -= exec_qty

            # Update resting order status
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED
                self._order_book.remove(resting)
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
        if not _strict_int(order_id):
            raise ValueError("order_id must be a strict int")
        if order_id not in self._orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self._orders[order_id]

        # (2) order not owned by user_id
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by {user_id}")

        # (3) order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Order {order_id} cannot be canceled (status: {order.status.value})")

        # Remove from book
        self._order_book.remove(order)

        # Unlock remaining funds
        account = self._accounts[user_id]
        if order.side == Side.BUY:
            unlock_cash = (order.price + self._fee_per_unit) * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            account.locked_asset -= order.remaining_qty
            account.asset += order.remaining_qty

        order.status = OrderStatus.CANCELED

        return {"order": order.to_dict()}

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self._accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        return self._accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        if not _strict_int(order_id):
            raise ValueError("order_id must be a strict int")
        if order_id not in self._orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self._orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self._order_book.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self._trades]

    def get_fee_summary(self) -> dict:
        return {"fee_per_unit": self._fee_per_unit, "total_fees": self._total_fees}
