from typing import Dict, List, Any
from mini_exchange.models import Account, Order, Trade, Side, OrderType, OrderStatus
from mini_exchange.orderbook import OrderBook

class MiniExchange:
    def __init__(self) -> None:
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.orderbook: OrderBook = OrderBook()
        self.next_order_id: int = 1
        self.next_trade_id: int = 1

    def _next_trade_id(self) -> int:
        tid = self.next_trade_id
        self.next_trade_id += 1
        return tid

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if not isinstance(cash, int) or isinstance(cash, bool) or cash < 0:
            raise ValueError("cash must be a non-negative strict int")
        if not isinstance(asset, int) or isinstance(asset, bool) or asset < 0:
            raise ValueError("asset must be a non-negative strict int")
        if user_id in self.accounts:
            raise ValueError(f"Account {user_id} already exists")

        account = Account(user_id=user_id, cash=cash, asset=asset)
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation
        # 1. unknown user_id
        if user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        
        # 2. invalid side or order_type
        if side not in (Side.BUY, Side.SELL):
            raise ValueError(f"Invalid side: {side}")
        if order_type not in (OrderType.LIMIT, OrderType.IOC, OrderType.FOK):
            raise ValueError(f"Invalid order_type: {order_type}")
        
        # 3. price or quantity not strict int or <= 0
        if not isinstance(price, int) or isinstance(price, bool) or price <= 0:
            raise ValueError("price must be a positive strict int")
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError("quantity must be a positive strict int")
        
        account = self.accounts[user_id]

        # 4. insufficient free balance
        if side == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient cash balance")
        else: # SELL
            if account.asset < quantity:
                raise ValueError("Insufficient asset balance")

        # FOK check before locking or mutating anything
        if order_type == OrderType.FOK:
            available_qty = self.orderbook.get_available_liquidity(side, price)
            if available_qty < quantity:
                # Execute NO trades, leave resting orders and balances completely unchanged
                # Allocate a new order_id, store order with filled_qty=0, remaining_qty=quantity, status="EXPIRED"
                order_id = self.next_order_id
                self.next_order_id += 1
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
                return {
                    "order": order.to_dict(),
                    "trades": []
                }

        # Locking on acceptance (LIMIT, IOC, and FOK when available_qty >= quantity)
        order_id = self.next_order_id
        order = Order(
            order_id=order_id,
            user_id=user_id,
            side=side,
            order_type=order_type,
            price=price,
            quantity=quantity
        )

        if side == Side.BUY:
            account.cash -= price * quantity
            account.locked_cash += price * quantity
        else:
            account.asset -= quantity
            account.locked_asset += quantity

        # Matching
        executed_trades = self.orderbook.match(order, self.accounts, self._next_trade_id)

        for trade in executed_trades:
            self.trades.append(trade)

        # Post-matching order handling based on order type
        if order_type == OrderType.LIMIT:
            if order.remaining_qty > 0:
                self.orderbook.add_order(order)
        elif order_type == OrderType.IOC:
            if order.remaining_qty > 0:
                # IOC remainder is never added to order book.
                # Immediately unlock remaining locked balance and set status to "EXPIRED"
                if side == Side.BUY:
                    unlock_cash = order.price * order.remaining_qty
                    account.locked_cash -= unlock_cash
                    account.cash += unlock_cash
                else:
                    unlock_asset = order.remaining_qty
                    account.locked_asset -= unlock_asset
                    account.asset += unlock_asset
                order.status = OrderStatus.EXPIRED
        elif order_type == OrderType.FOK:
            # FOK with available_qty >= quantity should be fully filled after match
            if order.remaining_qty > 0:
                # Should not happen since available_qty >= quantity, but handle safely if any discrepancy
                if side == Side.BUY:
                    unlock_cash = order.price * order.remaining_qty
                    account.locked_cash -= unlock_cash
                    account.cash += unlock_cash
                else:
                    unlock_asset = order.remaining_qty
                    account.locked_asset -= unlock_asset
                    account.asset += unlock_asset
                order.status = OrderStatus.EXPIRED

        self.orders[order_id] = order
        self.next_order_id += 1

        return {
            "order": order.to_dict(),
            "trades": [t.to_dict() for t in executed_trades]
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # 1. unknown/invalid user_id or order_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError("Invalid or unknown user_id")
        if not isinstance(order_id, int) or isinstance(order_id, bool) or order_id not in self.orders:
            raise ValueError("Invalid or unknown order_id")

        order = self.orders[order_id]

        # 2. order not owned by user_id
        if order.user_id != user_id:
            raise PermissionError("Order does not belong to user_id")

        # 3. order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Cannot cancel order with status {order.status}")

        # Remove from orderbook
        removed = self.orderbook.remove_order(order_id)
        if removed is None:
            raise ValueError("Order not found in orderbook")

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
            raise ValueError("Unknown or invalid user_id")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        if not isinstance(order_id, int) or isinstance(order_id, bool) or order_id not in self.orders:
            raise ValueError("Unknown or invalid order_id")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]
