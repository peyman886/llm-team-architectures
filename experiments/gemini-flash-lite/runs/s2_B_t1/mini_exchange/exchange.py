from typing import Dict, Any, List
from copy import deepcopy
from .models import Account, Order, Trade, Side, OrderType, OrderStatus, validate_strict_int
from .orderbook import OrderBook

class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id = 1
        self._next_trade_id = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        if not isinstance(user_id, str) or isinstance(user_id, bool) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        validate_strict_int(cash, "cash", allow_zero=True)
        validate_strict_int(asset, "asset", allow_zero=True)

        acc = Account(user_id=user_id, cash=cash, locked_cash=0, asset=asset, locked_asset=0)
        self.accounts[user_id] = acc
        return acc.to_dict()

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or isinstance(user_id, bool) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        validate_strict_int(order_id, "order_id", allow_zero=False)
        if order_id not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_book_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation precedence:
        # (1) unknown user_id -> ValueError
        if not isinstance(user_id, str) or isinstance(user_id, bool) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        
        # (2) invalid side or order_type -> ValueError
        if side not in {Side.BUY.value, Side.SELL.value}:
            raise ValueError(f"Invalid side: {side}")
        if order_type not in {OrderType.LIMIT.value, OrderType.IOC.value, OrderType.FOK.value}:
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0 -> ValueError
        validate_strict_int(price, "price", allow_zero=False, positive_only=True)
        validate_strict_int(quantity, "quantity", allow_zero=False, positive_only=True)

        # (4) insufficient free balance -> ValueError
        acc = self.accounts[user_id]
        if side == Side.BUY.value:
            cost = price * quantity
            if acc.cash < cost:
                raise ValueError("Insufficient cash free balance")
        else:
            if acc.asset < quantity:
                raise ValueError("Insufficient asset free balance")

        # FOK check before executing ANY trade or modifying book / balances
        if order_type == OrderType.FOK.value:
            available_qty = self.orderbook.get_available_qty(side, price)
            if available_qty < quantity:
                # Execute NO trades, leave all resting orders and account balances unchanged.
                order_id = self._next_order_id
                self._next_order_id += 1
                order = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side,
                    order_type=order_type,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    status=OrderStatus.EXPIRED.value
                )
                self.orders[order_id] = order
                return {
                    "order": order.to_dict(),
                    "trades": []
                }

        # Create tentative order state & lock balance
        order_id = self._next_order_id
        order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity,
            filled_qty=0,
            status=OrderStatus.OPEN.value
        )

        # Lock balances
        if side == Side.BUY.value:
            cost = price * quantity
            acc.cash -= cost
            acc.locked_cash += cost
        else:
            acc.asset -= quantity
            acc.locked_asset += quantity

        executed_trades: List[Trade] = []

        # Matching loop
        while order.remaining_qty > 0:
            if side == Side.BUY.value:
                best_ask = self.orderbook.get_best_ask()
                if best_ask is None or best_ask.price > order.price:
                    break
                resting = best_ask
            else:
                best_bid = self.orderbook.get_best_bid()
                if best_bid is None or best_bid.price < order.price:
                    break
                resting = best_bid

            exec_qty = min(order.remaining_qty, resting.remaining_qty)
            trade_price = resting.price

            buyer_id = order.user_id if side == Side.BUY.value else resting.user_id
            seller_id = resting.user_id if side == Side.BUY.value else order.user_id

            buyer_order = order if side == Side.BUY.value else resting
            seller_order = resting if side == Side.BUY.value else order

            buyer_acc = self.accounts[buyer_id]
            seller_acc = self.accounts[seller_id]

            # Settlement per match:
            buyer_acc.locked_cash -= buyer_order.price * exec_qty
            buyer_acc.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_acc.asset += exec_qty

            seller_acc.locked_asset -= exec_qty
            seller_acc.cash += trade_price * exec_qty

            # Update orders
            buyer_order.filled_qty += exec_qty
            buyer_order.remaining_qty -= exec_qty
            seller_order.filled_qty += exec_qty
            seller_order.remaining_qty -= exec_qty

            # Update resting order status & book removal if filled
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED.value
                self.orderbook.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED.value

            trade = Trade(
                trade_id=self._next_trade_id,
                buy_order_id=buyer_order.order_id,
                sell_order_id=seller_order.order_id,
                buyer_id=buyer_id,
                seller_id=seller_id,
                price=trade_price,
                quantity=exec_qty
            )
            self._next_trade_id += 1
            self.trades.append(trade)
            executed_trades.append(trade)

        # Update incoming order status and book insertion based on order type
        if order.remaining_qty == 0:
            order.status = OrderStatus.FILLED.value
        else:
            if order_type == OrderType.IOC.value:
                # IOC remainder is never added to order book, immediately unlock remaining locked balance
                order.status = OrderStatus.EXPIRED.value
                if side == Side.BUY.value:
                    unlock_cash = order.price * order.remaining_qty
                    acc.locked_cash -= unlock_cash
                    acc.cash += unlock_cash
                else:
                    unlock_asset = order.remaining_qty
                    acc.locked_asset -= unlock_asset
                    acc.asset += unlock_asset
            elif order_type == OrderType.FOK.value:
                # FOK shouldn't reach here with remaining_qty > 0 because of available_qty check,
                # but if it does, treat similarly or FILLED.
                order.status = OrderStatus.FILLED.value if order.remaining_qty == 0 else OrderStatus.EXPIRED.value
            else:
                # LIMIT order
                if order.filled_qty == 0:
                    order.status = OrderStatus.OPEN.value
                    self.orderbook.add_order(order)
                else:
                    order.status = OrderStatus.PARTIALLY_FILLED.value
                    self.orderbook.add_order(order)

        self.orders[order_id] = order
        self._next_order_id += 1

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in executed_trades]
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation precedence:
        # (1) unknown/invalid user_id or order_id -> ValueError
        if not isinstance(user_id, str) or isinstance(user_id, bool) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        validate_strict_int(order_id, "order_id", allow_zero=False)
        if order_id not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")

        order = self.orders[order_id]

        # (2) order not owned by user_id -> PermissionError
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by user {user_id}")

        # (3) order status not OPEN or PARTIALLY_FILLED -> ValueError
        if order.status not in {OrderStatus.OPEN.value, OrderStatus.PARTIALLY_FILLED.value}:
            raise ValueError(f"Order status is {order.status}, cannot cancel")

        # Remove from book
        self.orderbook.remove_order(order_id)
        order.status = OrderStatus.CANCELED.value

        # Unlock remaining funds
        acc = self.accounts[user_id]
        if order.side == Side.BUY.value:
            unlock_cash = order.price * order.remaining_qty
            acc.locked_cash -= unlock_cash
            acc.cash += unlock_cash
        else:
            unlock_asset = order.remaining_qty
            acc.locked_asset -= unlock_asset
            acc.asset += unlock_asset

        return {"order": order.to_dict()}
