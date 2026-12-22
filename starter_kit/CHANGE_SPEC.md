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