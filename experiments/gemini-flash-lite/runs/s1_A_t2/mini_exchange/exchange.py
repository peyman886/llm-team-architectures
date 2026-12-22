from typing import Dict, List, Any, Optional
copy = lambda d: {k: v for k, v in d.items()} # helper or deepcopy-like for dicts

from .models import validate_strict_int, Account, Order, Trade, Side, OrderType, OrderStatus
from .orderbook import OrderBook

class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.orderbook = OrderBook()
        self.next_order_id = 1
        self.next_trade_id = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        validate_strict_int(cash, "cash")
        validate_strict_int(asset, "asset")
        if cash < 0 or asset < 0:
            raise ValueError("Initial cash and asset must be >= 0")

        account = Account(user_id=user_id, cash=cash, locked_cash=0, asset=asset, locked_asset=0)
        self.accounts[user_id] = account
        return account.to_dict()

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        validate_strict_int(order_id, "order_id")
        if order_id not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.to_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        validate_strict_int(order_id, "order_id")
        if order_id not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")

        order = self.orders[order_id]
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by {user_id}")
        if order.status not in {OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED}:
            raise ValueError(f"Order status is {order.status}, cannot cancel")

        # Remove from book
        removed = self.orderbook.remove_order(order_id)
        if removed is None:
            raise ValueError(f"Order {order_id} not found in orderbook")

        # Unlock funds
        account = self.accounts[user_id]
        if order.side == Side.BUY:
            unlock_amt = order.price * order.remaining_qty
            account.locked_cash -= unlock_amt
            account.cash += unlock_amt
        else:
            unlock_amt = order.remaining_qty
            account.locked_asset -= unlock_amt
            account.asset += unlock_amt

        order.status = OrderStatus.CANCELED
        return {"order": order.to_dict()}

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation precedence:
        # (1) unknown user_id -> ValueError
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")

        # (2) invalid side or order_type -> ValueError
        if side not in {Side.BUY, Side.SELL}:
            raise ValueError(f"Invalid side: {side}")
        if order_type not in {OrderType.LIMIT}:
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0 -> ValueError
        validate_strict_int(price, "price")
        validate_strict_int(quantity, "quantity")
        if price <= 0:
            raise ValueError("price must be > 0")
        if quantity <= 0:
            raise ValueError("quantity must be > 0")

        # (4) insufficient free balance -> ValueError
        account = self.accounts[user_id]
        if side == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient free cash")
        else:
            required_asset = quantity
            if account.asset < required_asset:
                raise ValueError("Insufficient free asset")

        # All validations passed; now lock balances and create order
        if side == Side.BUY:
            required_cash = price * quantity
            account.cash -= required_cash
            account.locked_cash += required_cash
        else:
            required_asset = quantity
            account.asset -= required_asset
            account.locked_asset += required_asset

        order_id = self.next_order_id
        order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity,
            filled_qty=0,
            remaining_qty=quantity,
            status=OrderStatus.OPEN
        )

        executed_trades: List[Trade] = []

        # Matching loop
        while order.remaining_qty > 0:
            resting = self.orderbook.peek_best_match(order)
            if resting is None:
                break

            # Match found!
            exec_qty = min(order.remaining_qty, resting.remaining_qty)
            trade_price = resting.prices if hasattr(resting, 'prices') else resting.price # resting.price

            buyer_id = order.user_id if order.side == Side.BUY else resting.user_id
            seller_id = resting.user_id if order.side == Side.BUY else order.user_id
            buy_order_id = order.order_id if order.side == Side.BUY else resting.order_id
            sell_order_id = resting.order_id if order.side == Side.BUY else order.order_id

            trade_id = self.next_trade_id
            self.next_trade_id += 1

            trade = Trade(
                trade_id=trade_id,
                buy_order_id=buy_order_id,
                sell_order_id=sell_order_id,
                buyer_id=buyer_id,
                seller_id=seller_id,
                price=trade_price,
                quantity=exec_qty
            )
            executed_trades.append(trade)
            self.trades.append(trade)

            # Settlement per match:
            # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
            # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
            buyer_order = order if order.side == Side.BUY else resting
            seller_order = resting if order.side == Side.BUY else order

            buyer_acc = self.accounts[buyer_id]
            seller_acc = self.accounts[seller_id]

            buyer_acc.locked_cash -= buyer_order.price * exec_qty
            buyer_acc.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_acc.asset += exec_qty

            seller_acc.locked_asset -= exec_qty
            seller_acc.cash += trade_price * exec_qty

            # Update orders
            order.filled_qty += exec_qty
            order.remaining_qty -= exec_qty
            resting.filled_qty += exec_qty
            resting.remaining_qty -= exec_qty

            # Update resting order status / removal from book
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED
                self.orderbook.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED

        # Finalize incoming order status and book placement
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED
        else:
            if order.filled_qty == 0:
                order.status = OrderStatus.OPEN
            else:
                order.status = OrderStatus.PARTIALLY_FILLED
            self.orderbook.add_order(order)

        self.orders[order_id] = order
        self.next_order_id += 1

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in executed_trades]
        }
