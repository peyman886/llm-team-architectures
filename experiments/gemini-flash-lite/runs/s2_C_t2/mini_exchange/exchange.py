from mini_exchange.models import Account, Order, Trade, Side, OrderType, OrderStatus, _validate_strict_int
from mini_exchange.orderbook import OrderBook


class MiniExchange:
    def __init__(self):
        self.accounts: dict[str, Account] = {}
        self.orders: dict[int, Order] = {}
        self.trades: list[Trade] = []
        self.orderbook = OrderBook()
        self.next_order_id = 1
        self.next_trade_id = 1

    def _get_next_trade_id(self) -> int:
        tid = self.next_trade_id
        self.next_trade_id += 1
        return tid

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        _validate_strict_int(cash, "cash")
        _validate_strict_int(asset, "asset")
        if cash < 0 or asset < 0:
            raise ValueError("cash and asset must be non-negative")

        account = Account(user_id=user_id, cash=cash, asset=asset)
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Error Precedence 1: unknown user_id
        if user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # Error Precedence 2: invalid side or order_type
        if side not in (Side.BUY, Side.SELL):
            raise ValueError(f"Invalid side: {side}")
        if order_type not in (OrderType.LIMIT, OrderType.IOC, OrderType.FOK):
            raise ValueError(f"Invalid order_type: {order_type}")

        # Error Precedence 3: price or quantity not strict int or <= 0
        _validate_strict_int(price, "price")
        _validate_strict_int(quantity, "quantity")
        if price <= 0 or quantity <= 0:
            raise ValueError("price and quantity must be positive ints")

        account = self.accounts[user_id]

        # Error Precedence 4: insufficient free balance
        if side == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError(f"Insufficient cash: required {required_cash}, have {account.cash}")
        else:
            if account.asset < quantity:
                raise ValueError(f"Insufficient asset: required {quantity}, have {account.asset}")

        # FOK check: if FOK, check available compatible liquidity before executing or locking
        if order_type == OrderType.FOK:
            available_qty = self.orderbook.get_available_liquidity(side, price)
            if available_qty < quantity:
                # FOK fail: execute NO trades, change no balances, allocate new order_id, store as EXPIRED
                order_id = self.next_order_id
                order = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side,
                    order_type=order_type,
                    price=price,
                    quantity=quantity
                )
                order.filled_qty = 0
                order.remaining_qty = quantity
                order.status = OrderStatus.EXPIRED
                self.orders[order_id] = order
                self.next_order_id += 1
                return {
                    "order": order.to_dict(),
                    "trades": []
                }

        # Validation passed. Now lock balances and create order.
        if side == Side.BUY:
            required_cash = price * quantity
            account.cash -= required_cash
            account.locked_cash += required_cash
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        order_id = self.next_order_id
        order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity
        )

        # Match order against orderbook
        executed_trades = self.orderbook.match(
            incoming_order=order,
            accounts=self.accounts,
            trades_list=self.trades,
            next_trade_id_func=self._get_next_trade_id
        )

        # If not fully filled and not IOC (IOC handled in match/expiry), add to orderbook
        if order.remaining_qty > 0 and order_type != OrderType.IOC:
            self.orderbook.add_order(order)

        # Store order
        self.orders[order_id] = order
        self.next_order_id += 1

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in executed_trades]
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Error Precedence 1: unknown/invalid user_id or order_id
        if not isinstance(user_id, str) or not user_id or user_id not in self.accounts:
            raise ValueError(f"Invalid or unknown user_id: {user_id}")
        _validate_strict_int(order_id, "order_id")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self.orders[order_id]

        # Error Precedence 2: order not owned by user_id
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by user {user_id}")

        # Error Precedence 3: order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Order status is {order.status}, cannot cancel")

        # Remove from orderbook
        self.orderbook.remove_order(order_id)

        # Update status and unlock funds
        order.status = OrderStatus.CANCELED
        account = self.accounts[user_id]

        if order.side == Side.BUY:
            unlock_cash = order.price * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            unlock_asset = order.remaining_qty
            account.locked_asset -= unlock_asset
            account.asset += unlock_asset

        return {
            "order": order.to_dict()
        }

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or not user_id or user_id not in self.accounts:
            raise ValueError(f"Invalid or unknown user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        _validate_strict_int(order_id, "order_id")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]
