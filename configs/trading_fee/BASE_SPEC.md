# Mini Exchange — Base Specification (Phase 1)

Implement a deterministic, pure-Python (Python 3.10+, standard library only) package named `mini_exchange` for a single-asset order book exchange.

## 1. Required Package Layout & Public API

```
mini_exchange/
  __init__.py   # must export MiniExchange
  models.py     # Side, OrderType, OrderStatus, Order, Trade, Account
  orderbook.py  # OrderBook (price-time priority matching & removal)
  exchange.py   # MiniExchange (accounts, locking, settlement, public API)
```

Required public methods on `MiniExchange`:

* `create_account(self, user_id: str, cash: int = 0, asset: int = 0) -> dict`
* `place_order(self, user_id: str, side: str, price: int, quantity: int, order_type: str = "LIMIT") -> dict`
* `cancel_order(self, user_id: str, order_id: int) -> dict`
* `get_account(self, user_id: str) -> dict`
* `get_order(self, order_id: int) -> dict`
* `get_orderbook(self) -> dict`
* `get_trades(self) -> list[dict]`

## 2. Types, IDs & Conservation Invariants

* All numeric values (`cash`, `asset`, `price`, `quantity`, `order_id`, `trade_id`) must be strict Python `int` (`isinstance(x, int) and not isinstance(x, bool)`). Reject `float` and `bool` with `ValueError`.
* `order_id` and `trade_id` start at `1` and increment by `1` for each accepted order or executed trade. Rejected calls must NOT consume IDs or mutate state.
* `Account` tracks `cash`, `locked_cash`, `asset`, `locked_asset` (locked fields start at `0`).
* Invariants (must hold after every operation):
  * `cash >= 0`, `locked_cash >= 0`, `asset >= 0`, `locked_asset >= 0`
  * `filled_qty >= 0`, `remaining_qty >= 0`, `filled_qty + remaining_qty == quantity`
  * `sum(u.cash + u.locked_cash)` and `sum(u.asset + u.locked_asset)` equal the sum of initial cash and assets of all accounts created so far, respectively. Creating an account adds its starting balances. Orders and trades conserve both totals.

## 3. LIMIT Order Locking, Matching & Settlement

* Phase 1 supports only `order_type="LIMIT"` and `side` in `{"BUY", "SELL"}` (exact uppercase).
* Locking on acceptance (before matching):
  * `BUY`: requires `cash >= price * quantity`; move `price * quantity` from `cash` to `locked_cash`.
  * `SELL`: requires `asset >= quantity`; move `quantity` from `asset` to `locked_asset`.
* Price-Time Priority:
  * Incoming `BUY` matches resting `SELL` where `sell.price <= buy.price`, ordered by lowest `price` ASC then oldest `order_id` ASC.
  * Incoming `SELL` matches resting `BUY` where `buy.price >= sell.price`, ordered by highest `price` DESC then oldest `order_id` ASC.
* Self-trades are allowed and follow the same priority and settlement rules.
* Execution price is ALWAYS the resting (maker) order's price (`trade_price = resting.price`).
* Deterministic settlement per match (`exec_qty = min(incoming.remaining_qty, resting.remaining_qty)`):
  * Buyer: `locked_cash -= buyer_order.price * exec_qty`; `cash += (buyer_order.price - trade_price) * exec_qty`; `asset += exec_qty`.
  * Seller: `locked_asset -= exec_qty`; `cash += trade_price * exec_qty`.
  * Update `filled_qty += exec_qty` and `remaining_qty -= exec_qty` on both orders.
* Status updates:
  * Resting order with `remaining_qty == 0` becomes `"FILLED"` and is removed from the book; otherwise `"PARTIALLY_FILLED"` and stays in the book.
  * Incoming `LIMIT` order after matching: if `remaining_qty == 0` -> `"FILLED"` (not added to book); else added to book with `"OPEN"` (if `filled_qty == 0`) or `"PARTIALLY_FILLED"` (if `filled_qty > 0`).

## 4. Cancellation (`cancel_order`)

* Cancels an `"OPEN"` or `"PARTIALLY_FILLED"` order owned by `user_id`.
* Removes order from book, sets status `"CANCELED"`, preserves `filled_qty` and `remaining_qty`.
* Unlocks remaining funds: `BUY` unlocks `order.price * order.remaining_qty` (`locked_cash -> cash`); `SELL` unlocks `order.remaining_qty` (`locked_asset -> asset`).

## 5. Validation & Error Precedence

Validate completely before mutating state; first violated rule determines the exception:

* `create_account`: `user_id` not non-empty `str` or duplicate, or `cash`/`asset` not strict `int` or `< 0` -> `ValueError`.
* `place_order`: (1) unknown `user_id` -> `ValueError`; (2) invalid `side` or `order_type` -> `ValueError`; (3) `price` or `quantity` not strict `int` or `<= 0` -> `ValueError`; (4) insufficient free balance -> `ValueError`.
* `cancel_order`: (1) unknown/invalid `user_id` or `order_id` -> `ValueError`; (2) order not owned by `user_id` -> `PermissionError`; (3) order status not `"OPEN"` or `"PARTIALLY_FILLED"` -> `ValueError`.
* `get_account` / `get_order`: unknown/invalid ID -> `ValueError`.

## 6. Exact Return Schemas (Must Return Deep Copies, JSON-Serializable)

* `create_account` / `get_account`: `{"user_id": str, "cash": int, "locked_cash": int, "asset": int, "locked_asset": int}`
* `get_order`: `{"order_id": int, "user_id": str, "side": str, "order_type": str, "price": int, "quantity": int, "filled_qty": int, "remaining_qty": int, "status": str}`
* `place_order`: `{"order": <order_dict>, "trades": [<trade_dict>, ...]}` (trades executed by this call in execution order)
* `cancel_order`: `{"order": <order_dict>}`
* `get_trades`: `[{"trade_id": int, "buy_order_id": int, "sell_order_id": int, "buyer_id": str, "seller_id": str, "price": int, "quantity": int}, ...]` (ascending `trade_id`)
* `get_orderbook`: `{"bids": [{"order_id": int, "user_id": str, "price": int, "remaining_qty": int}, ...], "asks": [...]}` (`bids`: `price` DESC, `order_id` ASC; `asks`: `price` ASC, `order_id` ASC)


---

The following change request is already implemented in the existing package.

# Mini Exchange — Change Request Specification (Phase 2: IOC & FOK)

Extend the existing `mini_exchange` package to support two immediate order types: `IOC` (Immediate-or-Cancel) and `FOK` (Fill-or-Kill). Do NOT change any public method signatures of `MiniExchange` and do NOT break existing `LIMIT` behavior or conservation invariants.

## Requirements

1. **Types & Status (`models.py`):**

   * Add `"IOC"` and `"FOK"` to `OrderType` (accepted by `place_order(..., order_type=...)`).
   * Add `"EXPIRED"` to `OrderStatus`.
   * Calling `cancel_order` on an `"EXPIRED"` order must raise `ValueError` (after ownership check).

2. **`IOC` (Immediate-or-Cancel):**

   * Validate inputs and lock funds identically to `LIMIT` (`BUY`: `price * quantity`; `SELL`: `quantity`).
   * Match immediately against compatible resting orders in price-time priority, settling all executed trades (including buyer price improvement).
   * If `remaining_qty == 0`: order status is `"FILLED"`.
   * If `remaining_qty > 0`: the remainder is **never added to the order book**. Immediately unlock the remaining locked balance (`BUY`: `order.price * order.remaining_qty` from `locked_cash -> cash`; `SELL`: `order.remaining_qty` from `locked_asset -> asset`). Set order status to `"EXPIRED"` (even if partially filled), keeping `filled_qty + remaining_qty == quantity`.

3. **`FOK` (Fill-or-Kill):**

   * Validate inputs and free balance identically to `LIMIT` (insufficient balance still raises `ValueError` without consuming `order_id`).
   * Before executing ANY trade or modifying the book, compute total available compatible resting liquidity (sum of `remaining_qty` of opposite-side resting orders with `sell.price <= buy.price` for `BUY`, or `buy.price >= sell.price` for `SELL`).
   * If `available_qty >= quantity`: lock funds, match completely in price-time priority, settle all trades, set status to `"FILLED"`, and return `{"order": <order_dict>, "trades": [...]}`.
   * If `available_qty < quantity`: execute **NO trades**, leave all resting orders and all account balances completely unchanged (no funds locked), allocate a new `order_id`, store the order with `filled_qty=0`, `remaining_qty=quantity`, `status="EXPIRED"`, and return `{"order": <order_dict>, "trades": []}`.

4. **Invariants:**

   * All cash/asset conservation invariants and `filled_qty + remaining_qty == quantity` must hold after every `IOC` and `FOK` order.
