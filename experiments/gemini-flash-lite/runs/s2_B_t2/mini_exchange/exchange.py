from typing import Dict, List, Any, Optional
import copy

from .models import Account, Order, Trade, Side, OrderStatus, OrderType, validate_strict_int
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
        self._validate_user_id(user_id)
        if user_id not in self.accounts:
            raise ValueError(f"Account {user_id} not found")

        if side not in (Side.BUY, Side.SELL):
            raise ValueError("Invalid side")
        if order_type not in (OrderType.LIMIT, OrderType.IOC, OrderType.FOK):
            raise ValueError("Invalid order_type")

        validate_strict_int(price, "price", 0, allow_zero=False)
        validate_strict_int(quantity, "quantity", 0, allow_zero=False)

        account = self.accounts[user_id]

        # Check balance before locking / doing FOK checks
        if side == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient cash free balance")
        else:
            required_asset = quantity
            if account.asset < required_asset:
                raise ValueError("Insufficient asset free balance")

        # FOK liquidity check before locking or execution
        if order_type == OrderType.FOK:
            dummy_incoming = Order(
                order_id=self._next_order_id,
                user_id=user_id,
                side=side,
                order_type=order_type,
                price=price,
                quantity=quantity,
                filled_qty=0,
                status=OrderStatus.OPEN,
            )
            matching_orders = self.orderbook.get_matching_orders(dummy_incoming)
            available_qty = sum(o.remaining_qty for o in matching_orders)

            if available_qty < quantity:
                # FOK failed: allocate order_id, store with status EXPIRED, do not modify balances/book/trades
                order_id = self._next_order_id
                expired_order = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side,
                    order_type=order_type,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    status=OrderStatus.EXPIRED,
                )
                self.orders[order_id] = expired_order
                self._next_order_id += 1
                return {
                    "order": expired_order.to_dict(),
                    "trades": [],
                }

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
            buyer_order = incoming if incoming.side == Side.BUY else resting
            buyer_account.locked_cash -= buyer_order.price * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update orders
            incoming.filled_qty += exec_qty
            incoming.remaining_qty = incoming.quantity - incoming.filled_qty

            resting.filled_qty += exec_qty
            resting.remaining_qty = resting.quantity - resting.filled_qty

            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED
                self.orderbook.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED

            if incoming.remaining_qty == 0:
                incoming.status = OrderStatus.FILLED
            else:
                incoming.status = OrderStatus.PARTIALLY_FILLED

        # Post-matching order disposition
        if incoming.remaining_qty > 0:
            if incoming.order_type == OrderType.LIMIT:
                if incoming.filled_qty > 0:
                    incoming.status = OrderStatus.PARTIALLY_FILLED
                else:
                    incoming.status = OrderStatus.OPEN
                self.orderbook.add_order(incoming)
            elif incoming.order_type in (OrderType.IOC, OrderType.FOK):
                # IOC or FOK remainder expires immediately; unlock remaining funds
                incoming.status = OrderStatus.EXPIRED
                if incoming.side == Side.BUY:
                    unlock_cash = incoming.price * incoming.remaining_qty
                    account.locked_cash -= unlock_cash
                    account.cash += unlock_cash
                else:
                    unlock_asset = incoming.remaining_qty
                    account.locked_asset -= unlock_asset
                    account.asset += unlock_asset
        else:
            incoming.status = OrderStatus.FILLED

        self.orders[order_id] = incoming
        self._next_order_id += 1

        return {
            "order": incoming.to_dict(),
            "trades": [t.to_dict() for t in executed_trades],
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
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

        self.orderbook.remove_order(order_id)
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

        return {"order": order.to_dict()}
