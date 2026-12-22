"""Public pytest suite for Mini Exchange — Phase 2 (IOC & FOK change request)."""

from __future__ import annotations

import pytest


TEST_WEIGHTS: dict[str, float] = {
    "test_c1_ioc_fok_accepted_and_expired_not_cancelable": 1.5,
    "test_c2_ioc_partial_fill_unlocks_remainder": 2.0,
    "test_c2_ioc_no_liquidity_expires_cleanly": 1.5,
    "test_c3_fok_insufficient_liquidity_atomic_noop": 2.0,
    "test_c4_fok_full_fill_multi_level": 2.0,
    "test_c4_ioc_full_fill_and_conservation": 1.5,
}

# Mapping from change propagation checkpoints (C1..C4) to test names
CPR_MAPPING: dict[str, list[str]] = {
    "C1": ["test_c1_ioc_fok_accepted_and_expired_not_cancelable"],
    "C2": [
        "test_c2_ioc_partial_fill_unlocks_remainder",
        "test_c2_ioc_no_liquidity_expires_cleanly",
    ],
    "C3": ["test_c3_fok_insufficient_liquidity_atomic_noop"],
    "C4": [
        "test_c4_fok_full_fill_multi_level",
        "test_c4_ioc_full_fill_and_conservation",
    ],
}


@pytest.fixture
def exchange():
    from mini_exchange import MiniExchange

    return MiniExchange()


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
    total_asset = sum(exchange.get_account(u)["asset"] + exchange.get_account(u)["locked_asset"] for u in users)
    assert total_cash == 2000
    assert total_asset == 10