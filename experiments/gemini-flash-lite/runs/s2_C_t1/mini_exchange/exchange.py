from typing import List, Dict, Any, Optional
from mini_exchange.models import Account, Order, Trade, Side, OrderType, OrderStatus
from mini_exchange.orderbook import OrderBook


class MiniExchange:
    def __init__(self):
        self.accounts: Dict[str, Account] = {}
        self.orders: Dict[int, Order] = {}
        self.trades: List[Trade] = []
        self.orderbook: OrderBook = OrderBook()
        self.next_order_id: int = 1
        self.next_trade_id: int = 1

    def create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict:
        # Validation 1: user_id not non-empty str or duplicate
        if not isinstance(user_id, str) or not user_id:
            raise ValueError("user_id must be a non-empty string")
        if user_id in self.accounts:
            raise ValueError(f"Account already exists for user_id: {user_id}")

        # Validation 2: cash or asset not strict int or < 0
        Account.validate_strict_int(cash, "cash")
        Account.validate_strict_int(asset, "asset")
        if cash < 0 or asset < 0:
            raise ValueError("Initial cash and asset must be >= 0")

        account = Account(user_id=user_id, cash=cash, locked_cash=0, asset=asset, locked_asset=0)
        self.accounts[user_id] = account
        return account.to_dict()

    def place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict:
        # Validation 1: unknown user_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")

        # Validation 2: invalid side or order_type
        if side not in (Side.BUY, Side.SELL) or order_type not in (OrderType.LIMIT, OrderType.IOC, OrderType.FOK):
            raise ValueError("Invalid side or order_type")

        # Validation 3: price or quantity not strict int or <= 0
        Account.validate_strict_int(price, "price")
        Account.validate_strict_int(quantity, "quantity")
        if price <= 0 or quantity <= 0:
            raise ValueError("Price and quantity must be > 0")

        account = self.accounts[user_id]

        # Validation 4: insufficient free balance
        if side == Side.BUY:
            required_cash = price * quantity
            if account.cash < required_cash:
                raise ValueError("Insufficient free cash")
        else:
            if account.asset < quantity:
                raise ValueError("Insufficient free asset")

        # For FOK, check available liquidity before locking or executing
        if order_type == OrderType.FOK:
            available_qty = self.orderbook.get_available_liquidity(side, price)
            if available_qty < quantity:
                # Execute NO trades, leave orders and balances unchanged, create order with status EXPIRED
                order_id = self.next_order_id
                self.next_order_id += 1
                order = Order(
                    order_id=order_id,
                    user_id=user_id,
                    side=side,
                    order_type=order_type,
                    price=price,
                    quantity=quantity,
                    filled_qty=0,
                    remaining_qty=quantity,
                    status=OrderStatus.EXPIRED,
                )
                self.orders[order.order_id] = order
                return {
                    "order": order.to_dict(),
                    "trades": [],
                }

        # Lock funds before creating/matching order (for LIMIT, IOC, and FOK when liquidity is sufficient)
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
            quantity=quantity,
            filled_qty=0,
            remaining_qty=quantity,
            status=OrderStatus.OPEN,
        )

        # Match order against the orderbook
        raw_matches = self.orderbook.match_order(order)

        executed_trades = []
        for inc, resting, trade_price, exec_qty in raw_matches:
            trade_id = self.next_trade_id
            self.next_trade_id += 1

            buy_order = order if inc.side == Side.BUY else resting
            sell_order = resting if inc.side == Side.BUY else order

            buyer = self.accounts[buy_order.user_id]
            seller = self.accounts[sell_order.user_id]

            buy_order_id = buy_order.order_id
            sell_order_id = sell_order.order_id

            # Settlement per match:
            # Buyer: locked_cash -= buyer_order.price * exec_qty; cash += (buyer_order.price - trade_price) * exec_qty; asset += exec_qty
            buyer.locked_cash -= buy_order.price * exec_qty
            buyer.cash += (buy_order.price - trade_price) * exec_qty
            buyer.asset += exec_qty

            # Seller: locked_asset -= exec_qty; cash += trade_price * exec_qty
            seller.locked_asset -= exec_qty
            seller.cash += trade_price * exec_qty

            trade = Trade(
                trade_id=trade_id,
                buy_order_id=buy_order_id,
                sell_order_id=sell_order_id,
                buyer_id=buyer.user_id,
                seller_id=seller.user_id,
                price=trade_price,
                quantity=exec_qty,
            )
            self.trades.append(trade)
            executed_trades.append(trade.to_dict())

        # If order is IOC and has remaining_qty > 0, unlock remaining locked balance and set EXPIRED
        if order.order_type == OrderType.IOC and order.remaining_qty > 0:
            order.status = OrderStatus.EXPIRED
            if order.side == Side.BUY:
                unlock_cash = order.price * order.remaining_qty
                account.locked_cash -= unlock_cash
                account.cash += unlock_cash
            else:
                unlock_asset = order.remaining_qty
                account.locked_asset -= unlock_asset
                account.asset += unlock_asset

        self.next_order_id += 1
        self.orders[order.order_id] = order

        return {
            "order": order.to_dict(),
            "trades": executed_trades,
        }

    def cancel_order(self, user_id: str, order_id: int) -> dict:
        # Validation 1: unknown/invalid user_id or order_id
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        Account.validate_strict_int(order_id, "order_id")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")

        order = self.orders[order_id]

        # Validation 2: order not owned by user_id
        if order.user_id != user_id:
            raise PermissionError("Order does not belong to user_id")

        # Validation 3: order status not OPEN or PARTIALLY_FILLED
        if order.status not in (OrderStatus.OPEN, OrderStatus.PARTIALLY_FILLED):
            raise ValueError(f"Cannot cancel order with status {order.status}")

        removed = self.orderbook.remove_order(order_id)
        if removed is None:
            raise ValueError("Order not found in orderbook")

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

    def get_account(self, user_id: str) -> dict:
        if not isinstance(user_id, str) or user_id not in self.accounts:
            raise ValueError(f"Unknown user_id: {user_id}")
        return self.accounts[user_id].to_dict()

    def get_order(self, order_id: int) -> dict:
        Account.validate_strict_int(order_id, "order_id")
        if order_id not in self.orders:
            raise ValueError(f"Unknown order_id: {order_id}")
        return self.orders[order_id].to_dict()

    def get_orderbook(self) -> dict:
        return self.orderbook.get_orderbook_dict()

    def get_trades(self) -> list[dict]:
        return [t.to_dict() for t in self.trades]
