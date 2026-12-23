"""Exchange implementation for the mini_exchange package."""

from .models import Side, OrderType, OrderStatus, Order, Trade, Account
from .orderbook import OrderBook


class MiniExchange:
    """Single-asset order book exchange with accounts, locking, and settlement."""

    def __init__(self):
        """Initialize the exchange with empty state."""
        self.accounts: dict[str, Account] = {}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.orderbook = OrderBook()
        self.next_order_id = 1
        self.next_trade_id = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        """Create a new account with initial balances.

        Args:
            user_id: Unique user identifier (non-empty string).
            cash: Initial cash balance (non-negative int).
            asset: Initial asset balance (non-negative int).

        Returns:
            Account dict representation.

        Raises:
            ValueError: On invalid inputs or duplicate user_id.
        """
        # Validate user_id
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account '{user_id}' already exists")

        # Validate cash
        if not isinstance(cash, int) or isinstance(cash, bool):
            raise ValueError("cash must be an int (not float or bool)")
        if cash < 0:
            raise ValueError("cash must be >= 0")

        # Validate asset
        if not isinstance(asset, int) or isinstance(asset, bool):
            raise ValueError("asset must be an int (not float or bool)")
        if asset < 0:
            raise ValueError("asset must be >= 0")

        account = Account(user_id, cash, asset)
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
        """Place a new order on the exchange.

        Args:
            user_id: The user placing the order.
            side: 'BUY' or 'SELL'.
            price: Order price (positive int).
            quantity: Order quantity (positive int).
            order_type: Order type, only 'LIMIT' supported.

        Returns:
            Dict with 'order' and 'trades' keys.

        Raises:
            ValueError: On validation failure.
        """
        # (1) Unknown user_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: '{user_id}'")

        # (2) Invalid side or order_type
        if side not in ("BUY", "SELL"):
            raise ValueError(f"Invalid side: '{side}'")
        if order_type != "LIMIT":
            raise ValueError(f"Invalid order_type: '{order_type}'")

        # (3) price or quantity not strict int or <= 0
        if not isinstance(price, int) or isinstance(price, bool):
            raise ValueError("price must be an int (not float or bool)")
        if price <= 0:
            raise ValueError("price must be > 0")
        if not isinstance(quantity, int) or isinstance(quantity, bool):
            raise ValueError("quantity must be an int (not float or bool)")
        if quantity <= 0:
            raise ValueError("quantity must be > 0")

        account = self.accounts[user_id]
        side_enum = Side(side)
        order_type_enum = OrderType(order_type)

        # (4) Insufficient free balance — lock funds
        if side_enum == Side.BUY:
            required = price * quantity
            if account.cash < required:
                raise ValueError(
                    f"Insufficient cash: need {required}, have {account.cash}"
                )
            account.cash -= required
            account.locked_cash += required
        else:  # SELL
            if account.asset < quantity:
                raise ValueError(
                    f"Insufficient asset: need {quantity}, have {account.asset}"
                )
            account.asset -= quantity
            account.locked_asset += quantity

        # Create the order
        order_id = self.next_order_id
        self.next_order_id += 1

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

        # Match against the order book
        trades_executed = self._match_order(order)

        # Determine final status of the incoming order
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        else:
            if order.filled_qty > 0:
                order.status = OrderStatus.PARTIALLY_FILLED
            else:
                order.status = OrderStatus.OPEN
            # Add to the book if still has remaining quantity
            self.orderbook.add_order(order)

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in trades_executed],
        }

    def _match_order(self, incoming_order: Order) -> list[Trade]:
        """Match an incoming order against resting orders in the book.

        Args:
            incoming_order: The order to match.

        Returns:
            List of trades executed during matching.
        """
        trades_executed = []

        # Get matching resting orders directly from the book
        if incoming_order.side == Side.BUY:
            # Match against asks where ask.price <= incoming.price
            matching = [
                ask for ask in self.orderbook.asks
                if ask.price <= incoming_order.price
            ]
            # Sort by price ASC, then order_id ASC (oldest first)
            matching.sort(key=lambda o: (o.price, o.order_id))
        else:
            # Match against bids where bid.price >= incoming.price
            matching = [
                bid for bid in self.orderbook.bids
                if bid.price >= incoming_order.price
            ]
            # Sort by price DESC, then order_id ASC (oldest first)
            matching.sort(key=lambda o: (-o.price, o.order_id))

        for resting_order in matching:
            if incoming_order.remaining_qty <= 0:
                break

            exec_qty = min(incoming_order.remaining_qty, resting_order.remaining_qty)
            trade_price = resting_order.price  # Execution price is the resting order's price

            # Determine buyer and seller
            if incoming_order.side == Side.BUY:
                buyer_order = incoming_order
                seller_order = resting_order
            else:
                buyer_order = resting_order
                seller_order = incoming_order

            # Settlement for buyer
            buyer_account = self.accounts[buyer_order.user_id]
            # Unlock the cash that was locked for this portion
            buyer_account.locked_cash -= buyer_order.price * exec_qty
            # Return the difference (buyer may have paid more than trade price)
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            # Credit the asset
            buyer_account.asset += exec_qty

            # Settlement for seller
            seller_account = self.accounts[seller_order.user_id]
            # Unlock the asset that was locked for this portion
            seller_account.locked_asset -= exec_qty
            # Credit cash at trade price
            seller_account.cash += trade_price * exec_qty

            # Update filled/remaining quantities on both orders
            buyer_order.filled_qty += exec_qty
            buyer_order.remaining_qty -= exec_qty
            resting_order.filled_qty += exec_qty
            resting_order.remaining_qty -= exec_qty

            # Create trade record
            trade_id = self.next_trade_id
            self.next_trade_id += 1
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

            # Update resting order status and remove from book if filled
            if resting_order.remaining_qty == 0:
                resting_order.status = OrderStatus.FILLED
                self.orderbook.remove_order(resting_order.order_id)
            else:
                resting_order.status = OrderStatus.PARTIALLY_FILLED

        return trades_executed

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        """Cancel an open or partially filled order.

        Args:
            user_id: The user requesting cancellation.
            order_id: The order to cancel.

        Returns:
            Dict with 'order' key containing the canceled order.

        Raises:
            ValueError: On invalid inputs or wrong status.
            PermissionError: If order not owned by user_id.
        """
        # (1) Unknown/invalid user_id or order_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: '{user_id}'")
        if not isinstance(order_id, int) or isinstance(order_id, bool):
            raise ValueError("order_id must be an int (not float or bool)")
        if order_id <= 0:
            raise ValueError("order_id must be > 0")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self.orders[order_id]

        # (2) Order not owned by user_id
        if order.user_id != user_id:
            raise PermissionError(
                f"Order {order_id} is not owned by user '{user_id}'"
            )

        # (3) Order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(
                f"Cannot cancel order with status '{order.status.value}'"
            )

        # Remove from the order book
        self.orderbook.remove_order(order_id)

        # Unlock remaining funds
        account = self.accounts[user_id]
        if order.side == Side.BUY:
            unlock_cash = order.price * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:  # SELL
            unlock_asset = order.remaining_qty
            account.locked_asset -= unlock_asset
            account.asset += unlock_asset

        # Update status
        order.status = OrderStatus.CANCELED

        return {"order": order.to_dict()}

    def get_account(self, user_id: str) -> dict:
        """Get account information.

        Args:
            user_id: The user to look up.

        Returns:
            Account dict representation.

        Raises:
            ValueError: If user_id is unknown.
        """
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: '{user_id}'")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        """Get order information.

        Args:
            order_id: The order to look up.

        Returns:
            Order dict representation.

        Raises:
            ValueError: If order_id is unknown.
        """
        if not isinstance(order_id, int) or isinstance(order_id, bool):
            raise ValueError("order_id must be an int (not float or bool)")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        """Get the current order book state.

        Returns:
            Dict with 'bids' and 'asks' lists.
        """
        return self.orderbook.to_dict()

    def get_trades(self) -> list[dict]:
        """Get all trades in ascending trade_id order.

        Returns:
            List of trade dicts.
        """
        return [t.to_dict() for t in self.trades]
