from typing import Dict, List, Any, Optional
import copy

from .models import Account, Order, Trade, Side, OrderStatus, validate_strict_int
from .orderbook import OrderBook


class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id = 1
        self._next_trade_id = 1

    def _validate_user_id(self, user_id: Any) -> str:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        return user_id

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Precedence checks for create_account
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        
        c = validate_strict_int(cash, "cash", 0)
        a = validate_strict_int(asset, "asset", 0)

        account = Account(user_id=user_id, cash=c, asset=a)
        self.accounts[user_id] = account
        return account.to_dict()

    def get_account(self, user_id: str) -> dict:
        self._validate_user_id(user_id)
        if user_id not in self.accounts:
            raise ValueError(f"Account {user_id} not found")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        validate_strict_int(order_id, "order_id", 1)
        if order_id not in self.orders:
            raise ValueError(f"Order {order_id} not found")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation precedence:
        # (1) unknown user_id -> ValueError
        # (2) invalid side or order_type -> ValueError
        # (3) price or quantity not strict int or <= 0 -> ValueError
        # (4) insufficient free balance -> ValueError

        self._validate_user_id(user_id)
        if user_id not in self.accounts:
            raise ValueError(f"Account {user_id} not found")

        if side not in (Side.BUY, Side.SELL):
            raise ValueError("Invalid side")
        if order_type not in ("LIMIT",):
            raise ValueError("Invalid order_type")

        validate_strict_int(price, "price", 0, allow_zero=False)
        validate_strict_int(quantity, "quantity", 0, allow_zero=False)

        account = self.accounts[user_id]

        # Check balance before locking
        if side == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient cash free balance")
        else:
            required_asset = quantity
            if account.asset < required_asset:
                raise ValueError("Insufficient asset free balance")

        # Mutate state: lock funds
        if side == Side.BUY:
            req_cash = price * quantity
            account.cash -= req_cash
            account.locked_cash += req_cash
        else:
            req_asset = quantity
            account.asset -= req_asset
            account.locked_asset += req_asset

        # Create incoming order
        order_id = self._next_order_id
        incoming = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity,
            filled_qty=0,
            status=OrderStatus.OPEN,
        )

        executed_trades: List[Trade] = []

        # Matching loop
        while incoming.remaining_qty > 0:
            matching_orders = self.orderbook.get_matching_orders(incoming)
            if not matching_orders:
                break

            resting = matching_orders[0]
            exec_qty = min(incoming.remaining_qty, resting.remaining_qty)
            trade_price = resting.price

            # Create trade
            buy_order_id = incoming.order_id if incoming.side == Side.BUY else resting.order_id
            sell_order_id = resting.order_id if incoming.side == Side.BUY else incoming.order_id
            buyer_id = incoming.user_id if incoming.side == Side.BUY else resting.user_id
            seller_id = resting.user_id if incoming.side == Side.BUY else incoming.user_id

            trade = Trade(
                trade_id=self._next_trade_id,
                buy_order_id=buy_order_id,
                sell_order_id=sell_order_id,
                buyer_id=buyer_id,
                seller_id=seller_id,
                price=trade_price,
                quantity=exec_qty,
            )
            self._next_trade_id += 1
            self.trades.append(trade)
            executed_trades.append(trade)

            buyer_account = self.accounts[buyer_id]
            seller_account = self.accounts[seller_id]

            # Settlement
            # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
            buyer_order = incoming if incoming.side == Side.BUY else resting
            buyer_account.locked_cash -= buyer_order.price * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update orders
            incoming.filled_qty += exec_qty
            incoming.remaining_qty = incoming.quantity - incoming.filled_qty

            resting.filled_qty += exec_qty
            resting.remaining_qty = resting.quantity - resting.filled_qty

            # Update resting order status / book removal
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED
                self.orderbook.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED

            # Update incoming status
            if incoming.remaining_qty == 0:
                incoming.status = OrderStatus.FILLED
            else:
                incoming.status = OrderStatus.PARTIALLY_FILLED

        # If incoming has remaining quantity, add to book
        if incoming.remaining_qty > 0:
            if incoming.filled_qty > 0:
                incoming.status = OrderStatus.PARTIALLY_FILLED
            else:
                incoming.status = OrderStatus.OPEN
            self.orderbook.add_order(incoming)

        self.orders[order_id] = incoming
        self._next_order_id += 1

        return {
            "order": incoming.to_dict(),
            "trades": [t.to_dict() for t in executed_trades],
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation precedence for cancel_order:
        # (1) unknown/invalid user_id or order_id -> ValueError
        # (2) order not owned by user_id -> PermissionError
        # (3) order status not "OPEN" or "PARTIALLY_FILLED" -> ValueError

        self._validate_user_id(user_id)
        if user_id not in self.accounts:
            raise ValueError(f"Account {user_id} not found")

        validate_strict_int(order_id, "order_id", 1)
        if order_id not in self.orders:
            raise ValueError(f"Order {order_id} not found")

        order = self.orders[order_id]
        if order.user_id != user_id:
            raise PermissionError("Order does not belong to user_id")

        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Order status is {order.status}, cannot cancel")

        # Remove from order book
        self.orderbook.remove_order(order_id)

        # Set status
        order.status = OrderStatus.CANCELED

        # Unlock remaining funds
        account = self.accounts[user_id]
        if order.side == Side.BUY:
            unlock_cash = order.price * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            unlock_asset = order.remaining_qty
            account.locked_asset -= unlock_asset
            account.asset += unlock_asset

        return {"order": order.to_dict()}
