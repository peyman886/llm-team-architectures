from typing import Dict, List, Any, Optional
copy = __import__('copy')

from .models import Account, Order, Trade, Side, OrderType, OrderStatus, validate_strict_int
from .orderbook import OrderBook

class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}  # order_id -> Order (all active or historical orders tracked)
        self.trades: List[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id = 1
        self._next_trade_id = 1
        # Track initial totals for conservation invariant verification
        self._initial_cash_total = 0
        self._initial_asset_total = 0

    def _verify_invariants(self):
        total_cash = sum(acc.cash + acc.locked_cash for acc in self.accounts.values())
        total_asset = sum(acc.asset + acc.locked_asset for acc in self.accounts.values())
        if total_cash != self._initial_cash_total:
            raise AssertionError(f"Cash conservation violated: {total_cash} != {self._initial_cash_total}")
        if total_asset != self._initial_asset_total:
            raise AssertionError(f"Asset conservation violated: {total_asset} != {self._initial_asset_total}")

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validation checks with exact precedence
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")
        validate_strict_int(cash, "cash", 0)
        validate_strict_int(asset, "asset", 0)

        account = Account(user_id=user_id, cash=cash, asset=asset)
        self.accounts[user_id] = account
        self._initial_cash_total += cash
        self._initial_asset_total += asset

        self._verify_invariants()
        return account.to_dict()

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        validate_strict_int(order_id, "order_id", 1)
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_snapshot()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation precedence (1) unknown user_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        
        # (2) invalid side or order_type
        if side not in (Side.BUY.value, Side.SELL.value):
            raise ValueError(f"Invalid side: {side}")
        if order_type not in (OrderType.LIMIT.value, OrderType.IOC.value, OrderType.FOK.value):
            raise ValueError(f"Invalid order_type: {order_type}")
        
        # (3) price or quantity not strict int or <= 0
        validate_strict_int(price, "price", 1)
        validate_strict_int(quantity, "quantity", 1)

        account = self.accounts[user_id]

        # (4) insufficient free balance
        if side == Side.BUY.value:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError(f"Insufficient cash: required {required_cash}, have {account.cash}")
        else:
            if account.asset < quantity:
                raise ValueError(f"Insufficient asset: required {quantity}, have {account.asset}")

        # Handle FOK availability check before locking or modifying anything
        if order_type == OrderType.FOK.value:
            available_qty = 0
            if side == Side.BUY.value:
                for ask in self.orderbook.asks:
                    if ask.price <= price:
                        available_qty += ask.remaining_qty
                    else:
                        break
            else:
                for bid in self.orderbook.bids:
                    if bid.price >= price:
                        available_qty += bid.remaining_qty
                    else:
                        break

            if available_qty < quantity:
                # FOK killed: store with status EXPIRED, filled_qty=0, remaining_qty=quantity, consume order_id
                order_id = self._next_order_id
                incoming = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side,
                    order_type=order_type,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    remaining_qty=quantity,
                    status=OrderStatus.EXPIRED.value
                )
                self._next_order_id += 1
                self.orders[order_id] = incoming
                self._verify_invariants()
                return {
                    "order": incoming.to_dict(),
                    "trades": []
                }

        # All validation passed (and FOK liquidity verified). Now perform locking and order matching.
        order_id = self._next_order_id
        incoming = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity,
            filled_qty=0,
            remaining_qty=quantity,
            status=OrderStatus.OPEN.value
        )

        # Lock funds
        if side == Side.BUY.value:
            req = price * quantity
            account.cash -= req
            account.locked_cash += req
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        executed_trades: List[Trade] = []

        # Matching loop
        if side == Side.BUY.value:
            while incoming.remaining_qty > 0 and self.orderbook.asks:
                best_ask = self.orderbook.asks[0]
                if best_ask.price <= incoming.price:
                    exec_qty = min(incoming.remaining_qty, best_ask.remaining_qty)
                    trade_price = best_ask.price
                    self._settle_trade(incoming, best_ask, exec_qty, trade_price, executed_trades)
                else:
                    break
        else:  # SELL
            while incoming.remaining_qty > 0 and self.orderbook.bids:
                best_bid = self.orderbook.bids[0]
                if best_bid.price >= incoming.price:
                    exec_qty = min(incoming.remaining_qty, best_bid.remaining_qty)
                    trade_price = best_bid.price
                    self._settle_trade(incoming, best_bid, exec_qty, trade_price, executed_trades)
                else:
                    break

        # Finalize incoming order status and book placement
        if order_type == OrderType.IOC.value:
            if incoming.remaining_qty == 0:
                incoming.status = OrderStatus.FILLED.value
            else:
                # Unlock remaining balance immediately
                if side == Side.BUY.value:
                    unlock_cash = price * incoming.remaining_qty
                    account.locked_cash -= unlock_cash
                    account.cash += unlock_cash
                else:
                    unlock_asset = incoming.remaining_qty
                    account.locked_asset -= unlock_asset
                    account.asset += unlock_asset
                incoming.status = OrderStatus.EXPIRED.value
        elif order_type == OrderType.FOK.value:
            # FOK with sufficient availability is fully filled
            incoming.status = OrderStatus.FILLED.value
        else:  # LIMIT
            if incoming.remaining_qty == 0:
                incoming.status = OrderStatus.FILLED.value
            else:
                if incoming.filled_qty == 0:
                    incoming.status = OrderStatus.OPEN.value
                    self.orderbook.add_order(incoming)
                else:
                    incoming.status = OrderStatus.PARTIALLY_FILLED.value
                    self.orderbook.add_order(incoming)

        # Commit order ID increment
        self._next_order_id += 1
        self.orders[order_id] = incoming

        self._verify_invariants()

        return {
            "order": incoming.to_dict(),
            "trades": [t.to_dict() for t in executed_trades]
        }

    def _settle_trade(self, incoming: Order, resting: Order, exec_qty: int, trade_price: int, executed_trades: List[Trade]):
        buyer_order = incoming if incoming.side == Side.BUY.value else resting
        seller_order = incoming if incoming.side == Side.SELL.value else resting

        buyer_acc = self.accounts[buyer_order.user_id]
        seller_acc = self.accounts[seller_order.user_id]

        # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
        buyer_acc.locked_cash -= buyer_order.price * exec_qty
        buyer_acc.cash += (buyer_order.price - trade_price) * exec_qty
        buyer_acc.asset += exec_qty

        # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
        seller_acc.locked_asset -= exec_qty
        seller_acc.cash += trade_price * exec_qty

        # Update quantities & statuses
        incoming.filled_qty += exec_qty
        incoming.remaining_qty -= exec_qty
        resting.filled_qty += exec_qty
        resting.remaining_qty -= exec_qty

        if resting.remaining_qty == 0:
            resting.status = OrderStatus.FILLED.value
            self.orderbook.remove_order(resting.order_id)
        else:
            resting.status = OrderStatus.PARTIALLY_FILLED.value
            if resting.side == Side.BUY.value:
                self.orderbook._sort_bids()
            else:
                self.orderbook._sort_asks()

        trade_id = self._next_trade_id
        self._next_trade_id += 1

        trade = Trade(
            trade_id=trade_id,
            buy_order_id=buyer_order.order_id,
            sell_order_id=seller_order.order_id,
            buyer_id=buyer_order.user_id,
            seller_id=seller_order.user_id,
            price=trade_price,
            quantity=exec_qty
        )
        self.trades.append(trade)
        executed_trades.append(trade)

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation precedence (1) unknown/invalid user_id or order_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        validate_strict_int(order_id, "order_id", 1)
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self.orders[order_id]

        # (2) order not owned by user_id -> PermissionError
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by user {user_id}")

        # (3) order status not OPEN or PARTIALLY_FILLED -> ValueError (including EXPIRED)
        if order.status not in (OrderStatus.OPEN.value, OrderStatus.PARTIALLY_FILLED.value):
            raise ValueError(f"Order status {order.status} cannot be canceled")

        # Remove from order book
        removed = self.orderbook.remove_order(order_id)
        if not removed:
            raise ValueError(f"Order {order_id} is not active in the order book")

        # Unlock remaining funds
        account = self.accounts[user_id]
        if order.side == Side.BUY.value:
            unlock_cash = order.price * order.remaining_qty
            account.locked_cash -= unlock_cash
            account.cash += unlock_cash
        else:
            unlock_asset = order.remaining_qty
            account.locked_asset -= unlock_asset
            account.asset += unlock_asset

        order.status = OrderStatus.CANCELED.value

        self._verify_invariants()

        return {"order": order.to_dict()}
