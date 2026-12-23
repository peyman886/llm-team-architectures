from mini_exchange.models import Side, OrderType, OrderStatus, Order, Trade, Account
from mini_exchange.orderbook import OrderBook


class MiniExchange:
    def __init__(self):
        self.accounts: dict[str, Account] = {}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id: int = 1
        self._next_trade_id: int = 1

    def _validate_strict_int(self, value, name: str) -> None:
        if not isinstance(value, int) or isinstance(value, bool):
            raise ValueError(f"{name} must be a strict int, got {type(value).__name__}")

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validate user_id
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        # Validate cash
        self._validate_strict_int(cash, "cash")
        if cash < 0:
            raise ValueError("cash must be >= 0")
        # Validate asset
        self._validate_strict_int(asset, "asset")
        if asset < 0:
            raise ValueError("asset must be >= 0")

        account = Account(user_id, cash, asset)
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int, quantity: int,
                    order_type: str = "LIMIT") -> dict:
        # Validation order per spec
        # 1. user_id not found
        if user_id not in self.accounts:
            raise ValueError(f"User {user_id} not found")

        # 2. invalid side
        if side not in ("BUY", "SELL"):
            raise ValueError(f"Invalid side: {side}")

        # 3. invalid order_type
        if order_type not in ("LIMIT", "IOC", "FOK"):
            raise ValueError(f"Invalid order_type: {order_type}")

        # 4. price validation
        self._validate_strict_int(price, "price")
        if price <= 0:
            raise ValueError("price must be > 0")

        # 5. quantity validation
        self._validate_strict_int(quantity, "quantity")
        if quantity <= 0:
            raise ValueError("quantity must be > 0")

        # 6. insufficient free balance
        account = self.accounts[user_id]
        side_enum = Side.BUY if side == "BUY" else Side.SELL

        if side_enum == Side.BUY:
            required = price * quantity
            if account.cash < required:
                raise ValueError("Insufficient free balance for BUY order")
        else:
            if account.asset < quantity:
                raise ValueError("Insufficient free balance for SELL order")

        # FOK: check available liquidity before locking
        if order_type == "FOK":
            available_qty = self._get_available_liquidity(side_enum, price)
            if available_qty < quantity:
                # Allocate order_id, store EXPIRED order, no lock, no trades
                order = Order(
                    order_id=self._next_order_id,
                    user_id=user_id,
                    side=side_enum,
                    order_type=OrderType.FOK,
                    price=price,
                    quantity=quantity
                )
                self._next_order_id += 1
                order.status = OrderStatus.EXPIRED
                self.orders[order.order_id] = order
                return {
                    "order": order.to_dict(),
                    "trades": []
                }

        # Lock funds/assets (for LIMIT, IOC, and FOK with sufficient liquidity)
        if side_enum == Side.BUY:
            account.cash -= price * quantity
            account.locked_cash += price * quantity
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        # Create order
        order_type_enum = OrderType.LIMIT
        if order_type == "IOC":
            order_type_enum = OrderType.IOC
        elif order_type == "FOK":
            order_type_enum = OrderType.FOK

        order = Order(
            order_id=self._next_order_id,
            user_id=user_id,
            side=side_enum,
            order_type=order_type_enum,
            price=price,
            quantity=quantity
        )
        self._next_order_id += 1
        self.orders[order.order_id] = order

        # Match against resting orders
        trades_executed = []
        matching_orders = self.orderbook.get_matching_orders(side_enum, price)

        for resting_order in matching_orders:
            if order.remaining_qty <= 0:
                break

            exec_qty = min(order.remaining_qty, resting_order.remaining_qty)
            trade_price = resting_order.price

            # Determine buyer and seller
            if side_enum == Side.BUY:
                # Incoming is buyer, resting is seller
                buyer_order = order
                seller_order = resting_order
            else:
                # Incoming is seller, resting is buyer
                buyer_order = resting_order
                seller_order = order

            buyer_account = self.accounts[buyer_order.user_id]
            seller_account = self.accounts[seller_order.user_id]

            # Settle buyer
            buyer_account.locked_cash -= buyer_order.price * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Settle seller
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update order states
            buyer_order.filled_qty += exec_qty
            buyer_order.remaining_qty -= exec_qty
            seller_order.filled_qty += exec_qty
            seller_order.remaining_qty -= exec_qty

            # Update statuses and remove fully filled resting order from book
            if resting_order.remaining_qty == 0:
                resting_order.status = OrderStatus.FILLED
                self.orderbook.remove_order(resting_order.order_id)
            else:
                resting_order.status = OrderStatus.PARTIALLY_FILLED

            if order.remaining_qty == 0:
                order.status = OrderStatus.FILLED

            # Create trade record
            trade = Trade(
                trade_id=self._next_trade_id,
                buy_order_id=buyer_order.order_id,
                sell_order_id=seller_order.order_id,
                buyer_id=buyer_order.user_id,
                seller_id=seller_order.user_id,
                price=trade_price,
                quantity=exec_qty
            )
            self._next_trade_id += 1
            self.trades.append(trade)
            trades_executed.append(trade.to_dict())

        # Handle incoming order status and book placement
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        elif order_type == "IOC":
            # IOC: unlock remainder, set EXPIRED, never add to book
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
            # LIMIT (or FOK that was fully matched but somehow has remaining - shouldn't happen)
            if order.filled_qty == 0:
                order.status = OrderStatus.OPEN
            else:
                order.status = OrderStatus.PARTIALLY_FILLED
            self.orderbook.add_order(order)

        return {
            "order": order.to_dict(),
            "trades": trades_executed
        }

    def _get_available_liquidity(self, side: Side, price: int) -> int:
        """Calculate total available liquidity for FOK check."""
        if side == Side.BUY:
            # Match against resting SELL orders where sell.price <= price
            return sum(o.remaining_qty for o in self.orderbook.asks if o.price <= price)
        else:
            # Match against resting BUY orders where buy.price >= price
            return sum(o.remaining_qty for o in self.orderbook.bids if o.price >= price)

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation order per spec
        # 1. user_id not found
        if user_id not in self.accounts:
            raise ValueError(f"User {user_id} not found")

        # Validate order_id is strict int
        self._validate_strict_int(order_id, "order_id")

        # 2. order_id not found
        if order_id not in self.orders:
            raise ValueError(f"Order {order_id} not found")

        order = self.orders[order_id]

        # 3. order not owned by user
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by {user_id}")

        # 4. order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Order {order_id} cannot be canceled (status: {order.status.value})")

        # Remove from book (after status validation)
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
        if user_id not in self.accounts:
            raise ValueError(f"User {user_id} not found")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        if order_id not in self.orders:
            raise ValueError(f"Order {order_id} not found")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_snapshot()

    def get_trades(self) -> list[dict]:
        return [trade.to_dict() for trade in self.trades]
