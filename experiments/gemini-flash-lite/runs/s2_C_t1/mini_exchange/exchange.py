from typing import Dict, List, Any
from mini_exchange.models import Account, Order, Trade, Side, OrderType, OrderStatus
from mini_exchange.orderbook import OrderBook

class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.order_book: OrderBook = OrderBook()
        self.next_order_id: int = 1
        self.next_trade_id: int = 1

    def _validate_strict_int(self, val: Any) -> bool:
        return isinstance(val, int) and not isinstance(val, bool)

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validation
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string.")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists.")
        if not self._validate_strict_int(cash) or cash < 0:
            raise ValueError("cash must be a strict non-negative int.")
        if not self._validate_strict_int(asset) or asset < 0:
            raise ValueError("asset must be a strict non-negative int.")

        account = Account(user_id=user_id, cash=cash, asset=asset)
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # (1) unknown user_id -> ValueError
        if user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        
        # (2) invalid side or order_type -> ValueError
        if side not in {Side.BUY, Side.SELL}:
            raise ValueError(f"Invalid side: {side}")
        if order_type not in {OrderType.LIMIT, OrderType.IOC, OrderType.FOK}:
            raise ValueError(f"Invalid order_type: {order_type}")

        # (3) price or quantity not strict int or <= 0 -> ValueError
        if not self._validate_strict_int(price) or price <= 0:
            raise ValueError("price must be a strict positive int.")
        if not self._validate_strict_int(quantity) or quantity <= 0:
            raise ValueError("quantity must be a strict positive int.")

        account = self.accounts[user_id]

        # For FOK, check available liquidity before locking or accepting
        if order_type == OrderType.FOK:
            available_qty = self.order_book.get_available_liquidity(side, price)
            if available_qty < quantity:
                # FOK fail: do NOT consume order_id, do NOT lock funds, store order with status EXPIRED
                order_id = self.next_order_id
                self.next_order_id += 1
                expired_order = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side,
                    order_type=order_type,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    status=OrderStatus.EXPIRED
                )
                self.orders[order_id] = expired_order
                return {
                    "order": expired_order.to_dict(),
                    "trades": []
                }

        # (4) insufficient free balance -> ValueError
        if side == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient cash free balance.")
        else:
            if account.asset < quantity:
                raise ValueError("Insufficient asset free balance.")

        # Lock funds
        if side == Side.BUY:
            required_cash = price * quantity
            account.cash -= required_cash
            account.locked_cash += required_cash
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        # Create incoming order
        order_id = self.next_order_id
        incoming = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity
        )

        # Match against order book
        matched_trades, exec_details = self.order_book.match(incoming)

        # Process settlement and update balances
        executed_trades = []
        for trade_draft, (resting_order, trade_price, exec_qty) in zip(matched_trades, exec_details):
            # Assign trade_id
            trade_id = self.next_trade_id
            self.next_trade_id += 1

            trade = Trade(
                trade_id=trade_id,
                buy_order_id=trade_draft.buy_order_id,
                sell_order_id=trade_draft.sell_order_id,
                buyer_id=trade_draft.buyer_id,
                seller_id=trade_draft.seller_id,
                price=trade_price,
                quantity=exec_qty
            )
            self.trades.append(trade)
            executed_trades.append(trade.to_dict())

            buyer_account = self.accounts[trade.buyer_id]
            seller_account = self.accounts[trade.seller_id]

            # Buyer settlement:
            buyer_account.locked_cash -= incoming.price * exec_qty
            buyer_account.cash += (incoming.price - trade_price) * exec_qty
            buyer_account.asset += exec_qty

            # Seller settlement:
            seller_account.locked_asset -= exec_qty
            seller_account.cash += trade_price * exec_qty

        # Finalize incoming order placement or status based on type
        self.next_order_id += 1
        self.orders[incoming.order_id] = incoming

        if order_type == OrderType.LIMIT:
            if incoming.remaining_qty > 0:
                self.order_book.add_order(incoming)
        elif order_type == OrderType.IOC:
            if incoming.remaining_qty > 0:
                # Unlock remaining locked balance and set status to EXPIRED
                if incoming.side == Side.BUY:
                    unlock_cash = incoming.price * incoming.remaining_qty
                    account.locked_cash -= unlock_cash
                    account.cash += unlock_cash
                else:
                    unlock_asset = incoming.remaining_qty
                    account.locked_asset -= unlock_asset
                    account.asset += unlock_asset
                incoming.status = OrderStatus.EXPIRED
        elif order_type == OrderType.FOK:
            # FOK that passed liquidity check must be fully filled
            if incoming.remaining_qty > 0:
                # Should not happen because of liquidity check, but safety check
                incoming.status = OrderStatus.EXPIRED
            else:
                incoming.status = OrderStatus.FILLED

        return {
            "order": incoming.to_dict(),
            "trades": executed_trades
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # (1) unknown/invalid user_id or order_id -> ValueError
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Invalid or unknown user_id: {user_id}")
        if not self._validate_strict_int(order_id) or order_id not in self.orders:
            raise ValueError(f"Invalid or unknown order_id: {order_id}")

        order = self.orders[order_id]

        # (2) order not owned by user_id -> PermissionError
        if order.user_id != user_id:
            raise PermissionError(f"Order {order_id} is not owned by user {user_id}.")

        # (3) order status not "OPEN" or "PARTIALLY_FILLED" -> ValueError
        if order.status not in {OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED}:
            raise ValueError(f"Order status {order.status} cannot be canceled.")

        # Remove from order book
        self.order_book.remove_order(order_id)

        # Update status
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

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown or invalid user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        if not self._validate_strict_int(order_id) or order_id not in self.orders:
            raise ValueError(f"Unknown or invalid order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.order_book.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]
