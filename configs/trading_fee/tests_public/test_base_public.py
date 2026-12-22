"""Regression suite of the trading-fee experiment.

The two public course suites (base + IOC/FOK) copied into one file, because in this experiment both phases
are already implemented before the change. The tests themselves are unchanged.
"""

from __future__ import annotations

import pytest

TEST_WEIGHTS: dict[str, float] = {
    "test_create_and_get_account": 1.0,
    "test_create_account_validation_errors": 1.0,
    "test_place_limit_order_locks_funds_and_orderbook": 1.5,
    "test_exact_full_match_and_settlement": 2.0,
    "test_partial_fill_incoming_and_resting": 2.0,
    "test_price_time_priority_ordering": 2.0,
    "test_price_improvement_refund": 2.0,
    "test_multi_level_sweep_single_order": 2.0,
    "test_cancel_open_and_partially_filled_order": 2.0,
    "test_cancel_order_errors_and_precedence": 1.5,
    "test_place_order_validation_errors": 1.5,
    "test_self_trade_allowed_and_conserves_balances": 1.0,
    "test_conservation_invariants_complex_sequence": 2.0,
    "test_deep_copy_isolation": 1.0,
    "test_get_account_and_get_order_not_found": 1.0,
    "test_c1_ioc_fok_accepted_and_expired_not_cancelable": 1.5,
    "test_c2_ioc_partial_fill_unlocks_remainder": 2.0,
    "test_c2_ioc_no_liquidity_expires_cleanly": 1.5,
    "test_c3_fok_insufficient_liquidity_atomic_noop": 2.0,
    "test_c4_fok_full_fill_multi_level": 2.0,
    "test_c4_ioc_full_fill_and_conservation": 1.5,
}


@pytest.fixture
def exchange():
    from mini_exchange import MiniExchange

    return MiniExchange()


def _assert_conservation(ex, users: list[str], total_cash: int, total_asset: int) -> None:
    cash_sum = 0
    asset_sum = 0
    for uid in users:
        acc = ex.get_account(uid)
        for field in ("cash", "locked_cash", "asset", "locked_asset"):
            val = acc[field]
            assert isinstance(val, int) and not isinstance(val, bool)
            assert val >= 0
        cash_sum += acc["cash"] + acc["locked_cash"]
        asset_sum += acc["asset"] + acc["locked_asset"]
    assert cash_sum == total_cash
    assert asset_sum == total_asset


def test_create_and_get_account(exchange):
    a = exchange.create_account("alice", cash=1000, asset=5)
    b = exchange.create_account("bob")
    assert a == {
        "user_id": "alice",
        "cash": 1000,
        "locked_cash": 0,
        "asset": 5,
        "locked_asset": 0,
    }
    assert b == {
        "user_id": "bob",
        "cash": 0,
        "locked_cash": 0,
        "asset": 0,
        "locked_asset": 0,
    }
    assert exchange.get_account("alice") == a
    assert exchange.get_account("bob") == b


def test_create_account_validation_errors(exchange):
    exchange.create_account("alice", cash=100)
    with pytest.raises(ValueError):
        exchange.create_account("alice", cash=50)  # duplicate
    for bad_id in ("", 123, None):
        with pytest.raises(ValueError):
            exchange.create_account(bad_id, cash=10)
    for bad_val in (-1, 10.5, True, False, "10"):
        with pytest.raises(ValueError):
            exchange.create_account("u_cash", cash=bad_val)
        with pytest.raises(ValueError):
            exchange.create_account("u_asset", asset=bad_val)


def test_place_limit_order_locks_funds_and_orderbook(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", asset=10)

    r1 = exchange.place_order("alice", "BUY", price=100, quantity=3)
    assert r1["trades"] == []
    assert r1["order"] == {
        "order_id": 1,
        "user_id": "alice",
        "side": "BUY",
        "order_type": "LIMIT",
        "price": 100,
        "quantity": 3,
        "filled_qty": 0,
        "remaining_qty": 3,
        "status": "OPEN",
    }
    assert exchange.get_account("alice")["cash"] == 700
    assert exchange.get_account("alice")["locked_cash"] == 300

    r2 = exchange.place_order("bob", "SELL", price=120, quantity=4)
    assert r2["trades"] == []
    assert r2["order"]["order_id"] == 2
    assert exchange.get_account("bob")["asset"] == 6
    assert exchange.get_account("bob")["locked_asset"] == 4

    ob = exchange.get_orderbook()
    assert ob == {
        "bids": [{"order_id": 1, "user_id": "alice", "price": 100, "remaining_qty": 3}],
        "asks": [{"order_id": 2, "user_id": "bob", "price": 120, "remaining_qty": 4}],
    }


def test_exact_full_match_and_settlement(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", asset=10)

    exchange.place_order("bob", "SELL", price=100, quantity=4)
    res = exchange.place_order("alice", "BUY", price=100, quantity=4)

    assert res["order"]["status"] == "FILLED"
    assert res["order"]["filled_qty"] == 4
    assert res["order"]["remaining_qty"] == 0
    assert exchange.get_order(1)["status"] == "FILLED"

    expected_trade = {
        "trade_id": 1,
        "buy_order_id": 2,
        "sell_order_id": 1,
        "buyer_id": "alice",
        "seller_id": "bob",
        "price": 100,
        "quantity": 4,
    }
    assert res["trades"] == [expected_trade]
    assert exchange.get_trades() == [expected_trade]
    assert exchange.get_orderbook() == {"bids": [], "asks": []}
    assert exchange.get_account("alice") == {
        "user_id": "alice",
        "cash": 600,
        "locked_cash": 0,
        "asset": 4,
        "locked_asset": 0,
    }
    assert exchange.get_account("bob") == {
        "user_id": "bob",
        "cash": 400,
        "locked_cash": 0,
        "asset": 6,
        "locked_asset": 0,
    }


def test_partial_fill_incoming_and_resting(exchange):
    exchange.create_account("alice", cash=2000)
    exchange.create_account("bob", asset=20)

    # Resting SELL qty 3, incoming BUY qty 5 -> resting FILLED, incoming PARTIALLY_FILLED (rem 2)
    exchange.place_order("bob", "SELL", price=100, quantity=3)
    res1 = exchange.place_order("alice", "BUY", price=100, quantity=5)
    assert res1["order"]["status"] == "PARTIALLY_FILLED"
    assert res1["order"]["filled_qty"] == 3
    assert res1["order"]["remaining_qty"] == 2
    assert len(res1["trades"]) == 1
    assert exchange.get_order(1)["status"] == "FILLED"
    assert exchange.get_account("alice")["locked_cash"] == 200
    assert exchange.get_account("alice")["cash"] == 1500

    # Incoming SELL qty 1 hits resting BUY (rem 2 -> rem 1)
    res2 = exchange.place_order("bob", "SELL", price=100, quantity=1)
    assert res2["order"]["status"] == "FILLED"
    assert exchange.get_order(2)["status"] == "PARTIALLY_FILLED"
    assert exchange.get_order(2)["remaining_qty"] == 1
    assert exchange.get_orderbook()["bids"][0]["remaining_qty"] == 1


def test_price_time_priority_ordering(exchange):
    exchange.create_account("s1", asset=10)
    exchange.create_account("s2", asset=10)
    exchange.create_account("s3", asset=10)
    exchange.create_account("buyer", cash=5000)

    exchange.place_order("s1", "SELL", price=105, quantity=2)  # id 1
    exchange.place_order("s2", "SELL", price=100, quantity=2)  # id 2 (best price, older)
    exchange.place_order("s3", "SELL", price=100, quantity=2)  # id 3 (best price, newer)

    ob = exchange.get_orderbook()
    assert [o["order_id"] for o in ob["asks"]] == [2, 3, 1]

    res = exchange.place_order("buyer", "BUY", price=105, quantity=3)
    assert [t["sell_order_id"] for t in res["trades"]] == [2, 3]
    assert [t["quantity"] for t in res["trades"]] == [2, 1]
    assert [t["price"] for t in res["trades"]] == [100, 100]

    # Verify bids ordering (price DESC, order_id ASC)
    exchange.create_account("b1", cash=2000)
    exchange.create_account("b2", cash=2000)
    exchange.place_order("b1", "BUY", price=90, quantity=1)  # id 5
    exchange.place_order("b2", "BUY", price=95, quantity=1)  # id 6
    exchange.place_order("b1", "BUY", price=95, quantity=1)  # id 7
    ob2 = exchange.get_orderbook()
    assert [o["order_id"] for o in ob2["bids"]] == [6, 7, 5]


def test_price_improvement_refund(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", asset=5)

    exchange.place_order("bob", "SELL", price=80, quantity=3)
    res = exchange.place_order("alice", "BUY", price=100, quantity=3)

    assert res["trades"][0]["price"] == 80
    # Alice locked 300, paid 240, refunded 60 -> cash = 760, locked_cash = 0
    assert exchange.get_account("alice") == {
        "user_id": "alice",
        "cash": 760,
        "locked_cash": 0,
        "asset": 3,
        "locked_asset": 0,
    }
    assert exchange.get_account("bob")["cash"] == 240


def test_multi_level_sweep_single_order(exchange):
    exchange.create_account("s1", asset=10)
    exchange.create_account("s2", asset=10)
    exchange.create_account("buyer", cash=5000)

    exchange.place_order("s1", "SELL", price=100, quantity=2)
    exchange.place_order("s2", "SELL", price=105, quantity=3)
    exchange.place_order("s1", "SELL", price=110, quantity=4)

    res = exchange.place_order("buyer", "BUY", price=110, quantity=7)
    assert res["order"]["status"] == "FILLED"
    assert [(t["trade_id"], t["price"], t["quantity"]) for t in res["trades"]] == [
        (1, 100, 2),
        (2, 105, 3),
        (3, 110, 2),
    ]
    assert exchange.get_account("buyer")["cash"] == 5000 - (200 + 315 + 220)
    assert exchange.get_account("buyer")["locked_cash"] == 0
    assert exchange.get_account("buyer")["asset"] == 7
    assert exchange.get_orderbook()["asks"] == [
        {"order_id": 3, "user_id": "s1", "price": 110, "remaining_qty": 2}
    ]


def test_cancel_open_and_partially_filled_order(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", asset=10)

    # Cancel OPEN BUY
    exchange.place_order("alice", "BUY", price=100, quantity=4)  # id 1
    c1 = exchange.cancel_order("alice", 1)
    assert c1["order"]["status"] == "CANCELED"
    assert c1["order"]["filled_qty"] == 0
    assert c1["order"]["remaining_qty"] == 4
    assert exchange.get_account("alice")["cash"] == 1000
    assert exchange.get_account("alice")["locked_cash"] == 0
    assert exchange.get_orderbook()["bids"] == []

    # Cancel PARTIALLY_FILLED SELL
    exchange.place_order("bob", "SELL", price=100, quantity=5)  # id 2
    exchange.place_order("alice", "BUY", price=100, quantity=2)  # id 3 fills 2 of id 2
    c2 = exchange.cancel_order("bob", 2)
    assert c2["order"]["status"] == "CANCELED"
    assert c2["order"]["filled_qty"] == 2
    assert c2["order"]["remaining_qty"] == 3
    assert exchange.get_account("bob")["asset"] == 8
    assert exchange.get_account("bob")["locked_asset"] == 0
    assert exchange.get_orderbook()["asks"] == []


def test_cancel_order_errors_and_precedence(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", asset=5)

    exchange.place_order("alice", "BUY", price=100, quantity=2)  # id 1
    # Unknown user or order -> ValueError
    with pytest.raises(ValueError):
        exchange.cancel_order("ghost", 1)
    with pytest.raises(ValueError):
        exchange.cancel_order("alice", 999)
    with pytest.raises(ValueError):
        exchange.cancel_order("alice", True)

    # Not owner -> PermissionError
    with pytest.raises(PermissionError):
        exchange.cancel_order("bob", 1)

    # Fill order 1, then verify precedence: wrong owner STILL raises PermissionError before status check
    exchange.place_order("bob", "SELL", price=100, quantity=2)
    with pytest.raises(PermissionError):
        exchange.cancel_order("bob", 1)
    with pytest.raises(ValueError):
        exchange.cancel_order("alice", 1)


def test_place_order_validation_errors(exchange):
    exchange.create_account("alice", cash=500, asset=2)

    with pytest.raises(ValueError):
        exchange.place_order("ghost", "BUY", 100, 1)
    for bad_side in ("buy", "sell", "HOLD", 1):
        with pytest.raises(ValueError):
            exchange.place_order("alice", bad_side, 100, 1)
    # This suite also runs after the change, when IOC and FOK are valid.
    for bad_type in ("limit", "MARKET", None):
        with pytest.raises(ValueError):
            exchange.place_order("alice", "BUY", 100, 1, order_type=bad_type)
    for bad_num in (0, -5, 1.5, True, False):
        with pytest.raises(ValueError):
            exchange.place_order("alice", "BUY", bad_num, 1)
        with pytest.raises(ValueError):
            exchange.place_order("alice", "BUY", 100, bad_num)
    with pytest.raises(ValueError):
        exchange.place_order("alice", "BUY", 100, 6)  # needs 600 > 500
    with pytest.raises(ValueError):
        exchange.place_order("alice", "SELL", 100, 3)  # needs 3 > 2

    # Ensure rejected calls consumed NO order_id and mutated NO balance
    r = exchange.place_order("alice", "BUY", 100, 1)
    assert r["order"]["order_id"] == 1
    assert exchange.get_account("alice")["cash"] == 400


def test_self_trade_allowed_and_conserves_balances(exchange):
    exchange.create_account("alice", cash=1000, asset=5)
    exchange.place_order("alice", "SELL", price=100, quantity=3)
    res = exchange.place_order("alice", "BUY", price=110, quantity=3)
    assert len(res["trades"]) == 1
    assert res["trades"][0]["price"] == 100
    assert exchange.get_account("alice") == {
        "user_id": "alice",
        "cash": 1000,
        "locked_cash": 0,
        "asset": 5,
        "locked_asset": 0,
    }


def test_conservation_invariants_complex_sequence(exchange):
    exchange.create_account("u1", cash=3000, asset=10)
    exchange.create_account("u2", cash=2000, asset=15)
    exchange.create_account("u3", cash=1000, asset=25)
    users = ["u1", "u2", "u3"]
    total_cash, total_asset = 6000, 50

    exchange.place_order("u1", "SELL", 105, 6)
    _assert_conservation(exchange, users, total_cash, total_asset)
    exchange.place_order("u2", "SELL", 100, 4)
    _assert_conservation(exchange, users, total_cash, total_asset)
    exchange.place_order("u3", "BUY", 106, 7)
    _assert_conservation(exchange, users, total_cash, total_asset)
    exchange.place_order("u1", "BUY", 99, 5)
    _assert_conservation(exchange, users, total_cash, total_asset)
    exchange.cancel_order("u1", 1)
    _assert_conservation(exchange, users, total_cash, total_asset)
    exchange.place_order("u3", "SELL", 98, 2)
    _assert_conservation(exchange, users, total_cash, total_asset)


def test_deep_copy_isolation(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", asset=10)

    acc = exchange.get_account("alice")
    acc["cash"] = 999999
    assert exchange.get_account("alice")["cash"] == 1000

    res = exchange.place_order("alice", "BUY", 100, 2)
    res["order"]["status"] = "HACKED"
    assert exchange.get_order(1)["status"] == "OPEN"

    ob = exchange.get_orderbook()
    ob["bids"][0]["price"] = 1
    ob["bids"].clear()
    assert exchange.get_orderbook()["bids"][0]["price"] == 100

    exchange.place_order("bob", "SELL", 100, 2)
    trades = exchange.get_trades()
    trades[0]["quantity"] = 999
    trades.clear()
    assert exchange.get_trades()[0]["quantity"] == 2


def test_get_account_and_get_order_not_found(exchange):
    with pytest.raises(ValueError):
        exchange.get_account("missing")
    with pytest.raises(ValueError):
        exchange.get_order(1)
    with pytest.raises(ValueError):
        exchange.get_order(True)


# --- phase 2: IOC and FOK --------------------------------------------------------------------------------


def test_c1_ioc_fok_accepted_and_expired_not_cancelable(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", cash=1000)

    r_ioc = exchange.place_order("alice", "BUY", price=100, quantity=2, order_type="IOC")
    assert r_ioc["order"]["order_type"] == "IOC"
    assert r_ioc["order"]["status"] == "EXPIRED"

    r_fok = exchange.place_order("alice", "BUY", price=100, quantity=2, order_type="FOK")
    assert r_fok["order"]["order_type"] == "FOK"
    assert r_fok["order"]["status"] == "EXPIRED"

    # Ownership check still precedes status check
    with pytest.raises(PermissionError):
        exchange.cancel_order("bob", r_ioc["order"]["order_id"])
    with pytest.raises(ValueError):
        exchange.cancel_order("alice", r_ioc["order"]["order_id"])
    with pytest.raises(ValueError):
        exchange.cancel_order("alice", r_fok["order"]["order_id"])


def test_c2_ioc_partial_fill_unlocks_remainder(exchange):
    exchange.create_account("alice", cash=1000)
    exchange.create_account("bob", asset=10)

    exchange.place_order("bob", "SELL", price=90, quantity=3)
    res = exchange.place_order("alice", "BUY", price=100, quantity=7, order_type="IOC")

    order = res["order"]
    assert order["status"] == "EXPIRED"
    assert order["filled_qty"] == 3
    assert order["remaining_qty"] == 4
    assert len(res["trades"]) == 1
    assert res["trades"][0]["price"] == 90
    assert res["trades"][0]["quantity"] == 3

    # Remainder must NOT rest in orderbook, and remaining locked cash must be unlocked
    assert exchange.get_orderbook() == {"bids": [], "asks": []}
    assert exchange.get_account("alice") == {
        "user_id": "alice",
        "cash": 1000 - 270,
        "locked_cash": 0,
        "asset": 3,
        "locked_asset": 0,
    }
    assert exchange.get_account("bob")["cash"] == 270
    assert exchange.get_account("bob")["locked_asset"] == 0


def test_c2_ioc_no_liquidity_expires_cleanly(exchange):
    exchange.create_account("bob", asset=10)
    exchange.create_account("alice", cash=1000)
    exchange.place_order("alice", "BUY", price=80, quantity=5)

    res = exchange.place_order("bob", "SELL", price=100, quantity=4, order_type="IOC")
    assert res["trades"] == []
    assert res["order"]["status"] == "EXPIRED"
    assert res["order"]["filled_qty"] == 0
    assert res["order"]["remaining_qty"] == 4
    assert exchange.get_account("bob")["asset"] == 10
    assert exchange.get_account("bob")["locked_asset"] == 0
    assert exchange.get_orderbook()["asks"] == []


def test_c3_fok_insufficient_liquidity_atomic_noop(exchange):
    exchange.create_account("s1", asset=10)
    exchange.create_account("s2", asset=10)
    exchange.create_account("buyer", cash=2000)

    exchange.place_order("s1", "SELL", price=95, quantity=3)
    exchange.place_order("s2", "SELL", price=100, quantity=4)
    exchange.place_order("s1", "SELL", price=105, quantity=5)  # price too high

    book_before = exchange.get_orderbook()
    s1_before = exchange.get_account("s1")
    s2_before = exchange.get_account("s2")
    buyer_before = exchange.get_account("buyer")

    # Compatible liquidity at price <= 100 is only 7, while FOK wants 8
    res = exchange.place_order("buyer", "BUY", price=100, quantity=8, order_type="FOK")
    assert res["trades"] == []
    assert res["order"]["order_id"] == 4
    assert res["order"]["status"] == "EXPIRED"
    assert res["order"]["filled_qty"] == 0
    assert res["order"]["remaining_qty"] == 8

    # Zero side effects anywhere
    assert exchange.get_orderbook() == book_before
    assert exchange.get_account("s1") == s1_before
    assert exchange.get_account("s2") == s2_before
    assert exchange.get_account("buyer") == buyer_before
    assert exchange.get_trades() == []


def test_c4_fok_full_fill_multi_level(exchange):
    exchange.create_account("s1", asset=10)
    exchange.create_account("s2", asset=10)
    exchange.create_account("buyer", cash=2000)

    exchange.place_order("s1", "SELL", price=90, quantity=3)
    exchange.place_order("s2", "SELL", price=100, quantity=5)

    res = exchange.place_order("buyer", "BUY", price=100, quantity=6, order_type="FOK")
    assert res["order"]["status"] == "FILLED"
    assert res["order"]["filled_qty"] == 6
    assert res["order"]["remaining_qty"] == 0
    assert [(t["price"], t["quantity"]) for t in res["trades"]] == [(90, 3), (100, 3)]
    assert exchange.get_account("buyer") == {
        "user_id": "buyer",
        "cash": 2000 - (270 + 300),
        "locked_cash": 0,
        "asset": 6,
        "locked_asset": 0,
    }
    assert exchange.get_orderbook()["asks"] == [
        {"order_id": 2, "user_id": "s2", "price": 100, "remaining_qty": 2}
    ]


def test_c4_ioc_full_fill_and_conservation(exchange):
    exchange.create_account("b1", cash=1000)
    exchange.create_account("b2", cash=1000)
    exchange.create_account("seller", asset=10)

    exchange.place_order("b1", "BUY", price=110, quantity=2)
    exchange.place_order("b2", "BUY", price=100, quantity=3)

    res = exchange.place_order("seller", "SELL", price=100, quantity=4, order_type="IOC")
    assert res["order"]["status"] == "FILLED"
    assert [(t["price"], t["quantity"]) for t in res["trades"]] == [(110, 2), (100, 2)]

    # Conservation check across all users
    users = ["b1", "b2", "seller"]
    total_cash = sum(exchange.get_account(u)["cash"] + exchange.get_account(u)["locked_cash"] for u in users)
    total_asset = sum(
        exchange.get_account(u)["asset"] + exchange.get_account(u)["locked_asset"] for u in users
    )
    assert total_cash == 2000
    assert total_asset == 10
