"""Our own extra tests for the base exchange. The agents never see them.

The public tests are few, and every agent may run them as often as it likes. These tests ask whether the code
is right beyond them. They contain no reference exchange: each test checks a rule of ``SPEC_COMPACT.md``
directly, or an invariant that every correct exchange must keep during a long random sequence.
"""

from __future__ import annotations

import json
import random

import pytest

TEST_WEIGHTS: dict[str, float] = {
    "test_partial_buy_locks_only_its_own_limit_price": 1.0,
    "test_cancel_after_improved_partial_fill_refunds_everything": 1.0,
    "test_incoming_sell_takes_the_best_bids_first": 1.0,
    "test_exact_balance_is_enough": 1.0,
    "test_rejected_calls_consume_no_ids_after_trades": 1.0,
    "test_wrong_id_types_are_value_errors": 1.0,
    "test_unhashable_input_is_a_value_error": 1.0,
    "test_owner_check_comes_after_id_check": 1.0,
    "test_every_result_is_an_independent_copy": 1.0,
    "test_results_are_plain_json": 1.0,
    "test_models_module_exports_the_required_names": 1.0,
    "test_random_limit_orders_keep_all_invariants": 2.0,
}

USERS = ("ann", "ben", "cem", "dia")


@pytest.fixture
def exchange():
    from mini_exchange import MiniExchange

    return MiniExchange()


def test_partial_buy_locks_only_its_own_limit_price(exchange):
    exchange.create_account("ann", cash=1000)
    exchange.create_account("ben", asset=10)
    exchange.place_order("ben", "SELL", 80, 3)
    exchange.place_order("ann", "BUY", 100, 5)
    # 3 units bought at 80; the other 2 stay in the book and lock 2 * 100
    account = exchange.get_account("ann")
    assert (account["cash"], account["locked_cash"], account["asset"]) == (1000 - 240 - 200, 200, 3)


def test_cancel_after_improved_partial_fill_refunds_everything(exchange):
    exchange.create_account("ann", cash=1000)
    exchange.create_account("ben", asset=10)
    exchange.place_order("ben", "SELL", 80, 3)
    exchange.place_order("ann", "BUY", 100, 5)
    order = exchange.cancel_order("ann", 2)["order"]
    assert (order["status"], order["filled_qty"], order["remaining_qty"]) == ("CANCELED", 3, 2)
    account = exchange.get_account("ann")
    assert (account["cash"], account["locked_cash"]) == (760, 0)


def test_incoming_sell_takes_the_best_bids_first(exchange):
    exchange.create_account("ann", cash=5000)
    exchange.create_account("ben", cash=5000)
    exchange.create_account("cem", asset=10)
    exchange.place_order("ann", "BUY", 90, 2)
    exchange.place_order("ben", "BUY", 95, 2)
    exchange.place_order("ann", "BUY", 95, 2)
    exchange.place_order("ben", "BUY", 80, 2)
    result = exchange.place_order("cem", "SELL", 85, 7)
    assert [(t["buy_order_id"], t["price"], t["quantity"]) for t in result["trades"]] == [
        (2, 95, 2),
        (3, 95, 2),
        (1, 90, 2),
    ]
    assert result["order"]["status"] == "PARTIALLY_FILLED"
    cem = exchange.get_account("cem")
    assert (cem["cash"], cem["asset"], cem["locked_asset"]) == (560, 3, 1)
    assert exchange.get_orderbook() == {
        "bids": [{"order_id": 4, "user_id": "ben", "price": 80, "remaining_qty": 2}],
        "asks": [{"order_id": 5, "user_id": "cem", "price": 85, "remaining_qty": 1}],
    }


def test_exact_balance_is_enough(exchange):
    exchange.create_account("ann", cash=300, asset=4)
    assert exchange.place_order("ann", "BUY", 100, 3)["order"]["status"] == "OPEN"
    assert exchange.place_order("ann", "SELL", 200, 4)["order"]["status"] == "OPEN"
    # everything is locked now, so locked money must not count as free money
    with pytest.raises(ValueError):
        exchange.place_order("ann", "BUY", 1, 1)
    with pytest.raises(ValueError):
        exchange.place_order("ann", "SELL", 1, 1)


def test_rejected_calls_consume_no_ids_after_trades(exchange):
    exchange.create_account("ann", cash=1000, asset=10)
    exchange.create_account("ben", cash=1000, asset=10)
    exchange.place_order("ann", "SELL", 10, 1)
    exchange.place_order("ben", "BUY", 10, 1)
    before = (exchange.get_account("ann"), exchange.get_orderbook(), exchange.get_trades())
    for bad in [
        ("ann", "BUY", 10_000, 1),
        ("ann", "SELL", 1, 99),
        ("ann", "BUY", 0, 1),
        ("zoe", "BUY", 1, 1),
    ]:
        with pytest.raises(ValueError):
            exchange.place_order(*bad)
    assert (exchange.get_account("ann"), exchange.get_orderbook(), exchange.get_trades()) == before
    exchange.place_order("ann", "SELL", 10, 1)
    result = exchange.place_order("ben", "BUY", 10, 1)
    assert (result["order"]["order_id"], result["trades"][0]["trade_id"]) == (4, 2)


def test_wrong_id_types_are_value_errors(exchange):
    exchange.create_account("ann", cash=100)
    exchange.place_order("ann", "BUY", 10, 1)
    # 1 == True == 1.0 in Python, so a plain dictionary lookup would accept these
    for bad_id in (True, 1.0, "1", None, 0, -1):
        with pytest.raises(ValueError):
            exchange.get_order(bad_id)
        with pytest.raises(ValueError):
            exchange.cancel_order("ann", bad_id)


def test_unhashable_input_is_a_value_error(exchange):
    exchange.create_account("ann", cash=100)
    with pytest.raises(ValueError):
        exchange.create_account(["ann"])
    with pytest.raises(ValueError):
        exchange.get_account(["ann"])
    with pytest.raises(ValueError):
        exchange.place_order("ann", ["BUY"], 10, 1)


def test_owner_check_comes_after_id_check(exchange):
    exchange.create_account("ann", cash=100)
    exchange.create_account("ben")
    exchange.place_order("ann", "BUY", 10, 1)
    with pytest.raises(ValueError):
        exchange.cancel_order("ben", 2)
    with pytest.raises(ValueError):
        exchange.cancel_order("zoe", 1)
    with pytest.raises(PermissionError):
        exchange.cancel_order("ben", 1)
    exchange.cancel_order("ann", 1)
    with pytest.raises(PermissionError):
        exchange.cancel_order("ben", 1)
    with pytest.raises(ValueError):
        exchange.cancel_order("ann", 1)


def test_every_result_is_an_independent_copy(exchange):
    created = exchange.create_account("ann", cash=1000, asset=10)
    created["cash"] = 0
    exchange.place_order("ann", "SELL", 10, 2)
    result = exchange.place_order("ann", "BUY", 10, 2)
    result["trades"][0]["price"] = 999
    result["trades"].clear()
    result["order"]["quantity"] = 999
    exchange.place_order("ann", "BUY", 5, 1)
    exchange.cancel_order("ann", 3)["order"]["status"] = "OPEN"
    assert exchange.get_account("ann")["cash"] == 1000
    assert exchange.get_trades()[0]["price"] == 10
    assert exchange.get_order(2)["quantity"] == 2
    assert exchange.get_order(3)["status"] == "CANCELED"


def test_results_are_plain_json(exchange):
    values = [exchange.create_account("ann", cash=1000, asset=10)]
    values.append(exchange.place_order("ann", "SELL", 10, 3))
    values.append(exchange.place_order("ann", "BUY", 12, 2))
    values.append(exchange.cancel_order("ann", 1))
    values += [exchange.get_order(2), exchange.get_orderbook(), exchange.get_trades()]
    for value in values:
        assert json.loads(json.dumps(value)) == value


def test_models_module_exports_the_required_names(exchange):
    from mini_exchange import models
    from mini_exchange.orderbook import OrderBook

    for name in ("Side", "OrderType", "OrderStatus", "Order", "Trade", "Account"):
        assert hasattr(models, name)
    assert isinstance(OrderBook, type)


def test_random_limit_orders_keep_all_invariants():
    from mini_exchange import MiniExchange

    for seed in range(8):
        play_and_check(MiniExchange(), random.Random(seed), ("LIMIT",))


# --- invariants of a correct exchange ---------------------------------------------------------------------


def play_and_check(exchange, rng: random.Random, order_types: tuple[str, ...], steps: int = 60) -> None:
    """Play random orders and cancellations, and check every invariant after every step."""
    for user in USERS:
        exchange.create_account(user, cash=rng.randrange(500, 3000), asset=rng.randrange(5, 40))
    cash = sum(exchange.get_account(user)["cash"] for user in USERS)
    asset = sum(exchange.get_account(user)["asset"] for user in USERS)
    placed = 0
    for _ in range(steps):
        open_ids = [o["order_id"] for side in exchange.get_orderbook().values() for o in side]
        if open_ids and rng.random() < 0.2:
            order = exchange.get_order(rng.choice(open_ids))
            exchange.cancel_order(order["user_id"], order["order_id"])
        else:
            order = (
                rng.choice(USERS),
                rng.choice(("BUY", "SELL")),
                rng.randrange(90, 111),
                rng.randrange(1, 9),
            )
            try:
                result = exchange.place_order(*order, order_type=rng.choice(order_types))
            except ValueError:  # not enough free balance: allowed, but must not leave a mark
                pass
            else:
                placed += 1
                assert result["order"]["order_id"] == placed
        check_invariants(exchange, placed, cash, asset)


def check_invariants(exchange, placed: int, cash: int, asset: int) -> None:
    accounts = [exchange.get_account(user) for user in USERS]
    orders = [exchange.get_order(order_id) for order_id in range(1, placed + 1)]
    trades, book = exchange.get_trades(), exchange.get_orderbook()

    # money and assets are neither created nor lost
    assert sum(a["cash"] + a["locked_cash"] for a in accounts) == cash
    assert sum(a["asset"] + a["locked_asset"] for a in accounts) == asset

    # exactly the open orders are in the book, sorted, and the two sides do not overlap
    waiting = [o for o in orders if o["status"] in ("OPEN", "PARTIALLY_FILLED")]
    bids = sorted((o for o in waiting if o["side"] == "BUY"), key=lambda o: (-o["price"], o["order_id"]))
    asks = sorted((o for o in waiting if o["side"] == "SELL"), key=lambda o: (o["price"], o["order_id"]))
    fields = ("order_id", "user_id", "price", "remaining_qty")
    assert book["bids"] == [{f: o[f] for f in fields} for o in bids]
    assert book["asks"] == [{f: o[f] for f in fields} for o in asks]
    assert not (bids and asks and bids[0]["price"] >= asks[0]["price"])

    # each account locks exactly what its waiting orders need
    for account in accounts:
        mine = [o for o in waiting if o["user_id"] == account["user_id"]]
        assert account["cash"] >= 0 and account["asset"] >= 0
        assert account["locked_cash"] == sum(
            o["price"] * o["remaining_qty"] for o in mine if o["side"] == "BUY"
        )
        assert account["locked_asset"] == sum(o["remaining_qty"] for o in mine if o["side"] == "SELL")

    # orders and trades tell the same story
    assert [t["trade_id"] for t in trades] == list(range(1, len(trades) + 1))
    for order in orders:
        side = "buy_order_id" if order["side"] == "BUY" else "sell_order_id"
        assert order["filled_qty"] == sum(t["quantity"] for t in trades if t[side] == order["order_id"])
        assert order["filled_qty"] + order["remaining_qty"] == order["quantity"]
        assert (order["status"] == "FILLED") == (order["remaining_qty"] == 0)
        assert (order["status"] == "OPEN") <= (order["filled_qty"] == 0)
    for trade in trades:
        buy, sell = orders[trade["buy_order_id"] - 1], orders[trade["sell_order_id"] - 1]
        resting = min(buy, sell, key=lambda o: o["order_id"])
        assert trade["price"] == resting["price"]
        assert sell["price"] <= trade["price"] <= buy["price"]
