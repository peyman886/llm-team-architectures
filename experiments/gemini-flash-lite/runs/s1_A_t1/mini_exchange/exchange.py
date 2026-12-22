from __future__ import annotations
from typing import Dict, List, Any, Optional
copy = __import__("copy")

from mini_exchange.models import Account, Order, Trade, validate_int
from mini_exchange.orderbook import OrderBook

class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.orderbook = OrderBook()
        self._next_order_id = 1
        self._next_trade_id = 1

    def _check_invariants(self) -> None:
        # Check cash and asset non-negativity
        for acc in self.accounts.values():
            if acc.cash < 0 or acc.locked_cash < 0 or acc.asset < 0 or acc.locked_asset < 0:
                raise AssertionError(f"Negative balance detected in account {acc.user_id}")

        # Check order quantity invariants
        for order in self.orders.values():
            if order.filled_qty < 0 or order.remaining_qty < 0:
                raise AssertionError(f"Negative quantity in order {order.order_id}")
            if order.filled_qty + order.remaining_qty != order.quantity:
                raise AssertionError(f"Quantity mismatch in order {order.order_id}")

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validation precedence:
        # user_id must be non-empty string
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")

        # Validate cash and asset are strict ints >= 0
        c = validate_int(cash, "cash", 0)
        a = validate_int(asset, "asset", 0)

        acc = Account(user_id=user_id, cash=c, locked_cash=0, asset=a, locked_asset=0)
        self.accounts[user_id] = acc
        self._check_invariants()
        return acc.to_dict()

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        oid = validate_int(order_id, "order_id")
        if oid not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self.orders[oid].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation precedence for cancel_order:
        # (1) unknown/invalid user_id or order_id -> ValueError
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        oid = validate_int(order_id, "order_id")
        if oid not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")

        order = self.orders[oid]

        # (2) order not owned by user_id -> PermissionError
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} not owned by user {user_id}")

        # (3) order status not "OPEN" or "PARTIALLY_FILLED" -> ValueError
        if order.status not in ("OPEN", "PARTIALLY_FILLED"):
            raise ValueError(f"Order status is {order.status}, cannot cancel")

        # Remove from order book
        self.orderbook.remove_order(oid)

        # Unlock remaining funds
        acc = self.accounts[user_id]
        if order.side == "BUY":
            unlock_amount = order.price * order.remaining_qty
            acc.locked_cash -= unlock_amount
            acc.cash += unlock_amount
        elif order.side == "SELL":
            unlock_amount = order.remaining_qty
            acc.locked_asset -= unlock_amount
            acc.asset += unlock_amount

        order.status = "CANCELED"
        self._check_invariants()
        return {"order": order.to_dict()}

    def place_order(
        self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT"
    ) -> dict:
        # Validation precedence for place_order:
        # (1) unknown user_id -> ValueError
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # (2) invalid side or order_type -> ValueError
        if not isinstance(side, str) or side not in ("BUY", "SELL"):
            raise ValueError(f"Invalid side: {side}")
        if not isinstance(order_type, str) or order_type not in ("LIMIT",):
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0 -> ValueError
        p = validate_int(price, "price", 0, allow_zero=False)
        q = validate_int(quantity, "quantity", 0, allow_zero=False)

        # (4) insufficient free balance -> ValueError
        acc = self.accounts[user_id]
        if side == "BUY":
            cost = p * q
            if acc.cash < cost:
                raise ValueError(f"Insufficient cash: required {cost}, have {acc.cash}")
        else:  # SELL
            if acc.asset < q:
                raise ValueError(f"Insufficient asset: required {q}, have {acc.asset}")

        # Lock funds on acceptance (before matching)
        if side == "BUY":
            cost = p * q
            acc.cash -= cost
            acc.locked_cash += cost
        else:
            acc.asset -= q
            acc.locked_asset += q

        # Create incoming order object
        order_id = self._next_order_id
        incoming_order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=p,
            quantity=q,
            filled_qty=0,
            remaining_qty=q,
            status="OPEN",
        )

        executed_trades: List[Trade] = []

        # Matching loop
        if side == "BUY":
            while incoming_order.remaining_qty > 0 and self.orderbook.asks:
                best_ask = self.orderbook.asks[0]
                if best_ask.price > incoming_order.price:
                    break  # No more matching asks

                # Match
                exec_qty = min(incoming_order.remaining_qty, best_ask.remaining_qty)
                trade_price = best_ask.price  # resting order price

                # Execute trade
                trade_id = self._next_trade_id
                self._next_trade_id += 1

                trade = Trade(
                    trade_id=trade_id,
                    buy_order_id=incoming_order.order_id,
                    sell_order_id=best_ask.order_id,
                    buyer_id=incoming_order.user_id,
                    seller_id=best_ask.user_id,
                    price=trade_price,
                    quantity=exec_qty,
                )
                executed_trades.append(trade)
                self.trades.append(trade)

                # Settlement for Buyer (incoming)
                # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
                buyer_acc = self.accounts[incoming_order.user_id]
                buyer_acc.locked_cash -= incoming_order.price * exec_qty
                buyer_acc.cash += (incoming_order.price - trade_price) * exec_qty
                buyer_acc.asset += exec_qty

                # Settlement for Seller (resting)
                # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
                seller_acc = self.accounts[best_ask.user_id]
                seller_acc.locked_asset -= exec_qty
                seller_acc.cash += trade_price * exec_qty

                # Update orders
                incoming_order.filled_qty += exec_qty
                incoming_order.remaining_qty -= exec_qty

                best_ask.filled_qty += exec_qty
                best_ask.remaining_qty -= exec_qty

                # Update best_ask status & book removal if filled
                if best_ask.remaining_qty == 0:
                    best_ask.status = "FILLED"
                    self.orderbook.asks.pop(0)
                else:
                    best_ask.status = "PARTIALLY_FILLED"
                    # Re-sort asks or maintain order (since price is same, order_id is same, just status changed)
        else:  # SELL
            while incoming_order.remaining_qty > 0 and self.orderbook.bids:
                best_bid = self.orderbook.bids[0]
                if best_bid.price < incoming_order.price:
                    break  # No more matching bids

                # Match
                exec_qty = min(incoming_order.remaining_qty, best_bid.remaining_qty)
                trade_price = best_bid.price  # resting order price

                # Execute trade
                trade_id = self._next_trade_id
                self._next_trade_id += 1

                trade = Trade(
                    trade_id=trade_id,
                    buy_order_id=best_bid.order_id,
                    sell_order_id=incoming_order.order_id,
                    buyer_id=best_bid.user_id,
                    seller_id=incoming_order.user_id,
                    price=trade_price,
                    quantity=exec_qty,
                )
                executed_trades.append(trade)
                self.trades.append(trade)

                # Settlement for Buyer (resting)
                # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
                buyer_acc = self.accounts[best_bid.user_id]
                buyer_acc.locked_cash -= best_bid.price * exec_qty
                buyer_acc.cash += (best_bid.price - trade_price) * exec_qty
                buyer_acc.asset += exec_qty

                # Settlement for Seller (incoming)
                # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
                seller_acc = self.accounts[incoming_order.user_id]
                seller_acc.locked_asset -= exec_qty
                seller_acc.cash += trade_price * exec_qty

                # Update orders
                incoming_order.filled_qty += exec_qty
                incoming_order.remaining_qty -= exec_qty

                best_bid.filled_qty += exec_qty
                best_bid.remaining_qty -= exec_qty

                # Update best_bid status & book removal if filled
                if best_bid.remaining_qty == 0:
                    best_bid.status = "FILLED"
                    self.orderbook.bids.pop(0)
                else:
                    best_bid.status = "PARTIALLY_FILLED"

        # Finalize incoming order status and orderbook placement
        if incoming_order.remaining_qty == 0:
            incoming_order.status = "FILLED"
        else:
            if incoming_order.filled_qty == 0:
                incoming_order.status = "OPEN"
            else:
                incoming_order.status = "PARTIALLY_FILLED"
            self.orderbook.add_order(incoming_order)

        # Store order in exchange
        self.orders[order_id] = incoming_order
        self._next_order_id += 1

        self._check_invariants()

        return {
            "order": incoming_order.to_dict(),
            "trades": [t.to_dict() for t in executed_trades],
        }
