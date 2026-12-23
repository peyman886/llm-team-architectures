import copy
from typing import Dict, List, Any
from mini_exchange.models import (
    Account,
    Order,
    Trade,
    Side,
    OrderType,
    OrderStatus,
    validate_strict_int,
)
from mini_exchange.orderbook import OrderBook


class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.order_book = OrderBook()
        self.next_order_id = 1
        self.next_trade_id = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        validate_strict_int(cash, "cash", 0)
        validate_strict_int(asset, "asset", 0)

        account = Account(user_id=user_id, cash=cash, locked_cash=0, asset=asset, locked_asset=0)
        self.accounts[user_id] = account
        return copy.deepcopy(account.to_dict())

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        return copy.deepcopy(self.accounts[user_id].to_dict())

    def get_order(self, order_id: int) -> dict:
        validate_strict_int(order_id, "order_id", 1, allow_zero=False)
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return copy.deepcopy(self.orders[order_id].to_dict())

    def get_orderbook(self) -> dict:
        return copy.deepcopy(self.order_book.to_dict())

    def get_trades(self) -> list[dict]:
        return copy.deepcopy([t.to_dict() for t in self.trades])

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation precedence for place_order:
        # (1) unknown user_id -> ValueError
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # (2) invalid side or order_type -> ValueError
        if side not in (Side.BUY.value, Side.SELL.value):
            raise ValueError(f"Invalid side: {side}")
        if order_type not in (OrderType.LIMIT.value,):
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0 -> ValueError
        validate_strict_int(price, "price", 1, allow_zero=False)
        validate_strict_int(quantity, "quantity", 1, allow_zero=False)

        account = self.accounts[user_id]

        # (4) insufficient free balance -> ValueError
        if side == Side.BUY.value:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient free cash")
        else:
            required_asset = quantity
            if account.asset < required_asset:
                raise ValueError("Insufficient free asset")

        # Validation passed, execute locking and matching state updates
        # Lock funds
        if side == Side.BUY.value:
            required_cash = price * quantity
            account.cash -= required_cash
            account.locked_cash += required_cash
        else:
            required_asset = quantity
            account.asset -= required_asset
            account.locked_asset += required_asset

        # Create incoming order
        order_id = self.next_order_id
        incoming_order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity,
            filled_qty=0,
            remaining_qty=quantity,
            status=OrderStatus.OPEN.value,
        )

        executed_trades_this_call: List[Trade] = []

        # Match against order book
        while incoming_order.remaining_qty > 0:
            best_resting = None
            if side == Side.BUY.value:
                best_resting = self.order_book.get_best_ask()
                if best_resting and best_resting.price <= incoming_order.price:
                    pass
                else:
                    break
            else:
                best_resting = self.order_book.get_best_bid()
                if best_resting and best_resting.price >= incoming_order.price:
                    pass
                else:
                    break

            # Perform match with best_resting
            resting = best_resting
            trade_price = resting.price
            exec_qty = min(incoming_order.remaining_qty, resting.remaining_qty)

            buyer_id = user_id if side == Side.BUY.value else resting.user_id
            seller_id = resting.user_id if side == Side.BUY.value else user_id

            buyer_order = incoming_order if side == Side.BUY.value else resting
            seller_order = resting if side == Side.BUY.value else incoming_order

            buyer_account = self.accounts[buyer_id]
            seller_account = self.accounts[seller_id]

            # Settlement
            # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
            buyer_account.locked_cash -= buyer_order.price * exec_qty
            buyer_account.cash += (buyer_order.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

            # Update orders
            buyer_order.filled_qty += exec_qty
            buyer_order.remaining_qty -= exec_qty
            seller_order.filled_qty += exec_qty
            seller_order.remaining_qty -= exec_qty

            # Update resting order status / book removal
            if resting.remaining_qty == 0:
                resting.status = OrderStatus.FILLED.value
                self.order_book.remove_order(resting.order_id)
            else:
                resting.status = OrderStatus.PARTIALLY_FILLED.value
                if resting.side == Side.BUY.value:
                    self.order_book._sort_bids()
                else:
                    self.order_book._sort_asks()

            # Create Trade
            trade_id = self.next_trade_id
            self.next_trade_id += 1
            trade = Trade(
                trade_id=trade_id,
                buy_order_id=buyer_order.order_id,
                sell_order_id=seller_order.order_id,
                buyer_id=buyer_id,
                seller_id=seller_id,
                price=trade_price,
                quantity=exec_qty,
            )
            self.trades.append(trade)
            executed_trades_this_call.append(trade)

        # After matching, update incoming order status and book insertion
        if incoming_order.remaining_qty == 0:
            incoming_order.status = OrderStatus.FILLED.value
        else:
            if incoming_order.filled_qty == 0:
                incoming_order.status = OrderStatus.OPEN.value
            else:
                incoming_order.status = OrderStatus.PARTIALLY_FILLED.value
            self.order_book.add_order(incoming_order)

        self.orders[incoming_order.order_id] = incoming_order
        self.next_order_id += 1

        return copy.deepcopy({
            "order": incoming_order.to_dict(),
            "trades": [t.to_dict() for t in executed_trades_this_call],
        })

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        validate_strict_int(order_id, "order_id", 1, allow_zero=False)
        if order_id not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")

        order = self.orders[order_id]

        if order.user_id != user_id:
            raise PermissionError("Order does not belong to user_id")

        if order.status not in (OrderStatus.OPEN.value, OrderStatus.PARTIALLY_FILLED.value):
            raise ValueError(f"Order cannot be canceled in status {order.status}")

        self.order_book.remove_order(order_id)
        order.status = OrderStatus.CANCELED.value

        account = self.accounts[user_id]
        if order.side == Side.BUY.value:
            unlock_cash = order.price * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            unlock_asset = order.remaining_qty
            account.locked_asset -= unlock_asset
            account.asset += unlock_asset

        return copy.deepcopy({"order": order.to_dict()})
