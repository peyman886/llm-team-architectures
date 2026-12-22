# Mini Exchange — Change Request Specification (Phase 3: Trading Fee)

Extend the existing `mini_exchange` package with a fixed trading fee. Do NOT change any existing public method signature of `MiniExchange` and do NOT break existing `LIMIT`, `IOC` or `FOK` behavior.

## Requirements

1. **Configuration & Report (`exchange.py`):**

   * The constructor becomes `MiniExchange(fee_per_unit: int = 0)`. `fee_per_unit` must be a strict `int` (no `bool`) and `>= 0`, otherwise `ValueError`.
   * With `fee_per_unit == 0` the exchange behaves exactly as before.
   * Add the public method `get_fee_summary(self) -> dict`. It returns `{"fee_per_unit": int, "total_fees": int}`, where `total_fees` is the sum of all fees collected so far (starts at `0`).

2. **Who pays, and locking:**

   * The buyer pays `fee_per_unit` for every traded unit, on top of the trade price. The seller pays nothing.
   * A `BUY` order (`LIMIT`, `IOC` and `FOK`) requires `cash >= (price + fee_per_unit) * quantity`, otherwise `ValueError`. On acceptance it moves `(price + fee_per_unit) * quantity` from `cash` to `locked_cash`. `SELL` orders lock assets as before.

3. **Settlement per match:**

   * Buyer: `locked_cash -= (buyer_order.price + fee_per_unit) * exec_qty`; `cash += (buyer_order.price - trade_price) * exec_qty`; `asset += exec_qty`.
   * Seller: unchanged (`cash += trade_price * exec_qty`).
   * Exchange: `total_fees += fee_per_unit * exec_qty`.
   * Order and trade schemas do not change. Fees never influence matching or priority.

4. **Unlocking:** wherever a `BUY` order gives back the lock of its remaining quantity (`cancel_order`, expired `IOC`), it gives back `(order.price + fee_per_unit) * order.remaining_qty`. A killed `FOK` still changes no balance.

5. **New cash invariant:** `sum(u.cash + u.locked_cash) + total_fees` equals the sum of the initial cash of all accounts created so far. The old cash invariant (without `total_fees`) holds only while no fee was collected. The asset invariant does not change.
