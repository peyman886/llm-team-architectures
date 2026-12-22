"""Public pytest suite for the second change request (trading fee). Written by us for the bonus experiment."""

from __future__ import annotations

import contextlib
import random

import pytest

TEST_WEIGHTS: dict[str, float] = {
    "test_c1_constructor_and_fee_summary": 1.5,
    "test_c1_zero_fee_changes_nothing": 1.0,
    "test_c2_buy_locks_price_plus_fee": 1.5,
    "test_c2_balance_check_includes_the_fee": 1.5,
    "test_c3_settlement_with_price_improvement": 2.0,
    "test_c3_cash_plus_fees_is_conserved": 2.0,
    "test_c4_cancel_returns_the_unused_fee": 1.5,
    "test_c4_ioc_and_fok_return_the_unused_fee": 1.5,
}

CPR_MAPPING: dict[str, list[str]] = {
    "C1": ["test_c1_constructor_and_fee_summary", "test_c1_zero_fee_changes_nothing"],
    "C2": ["test_c2_buy_locks_price_plus_fee", "test_c2_balance_check_includes_the_fee"],
    "C3": ["test_c3_settlement_with_price_improvement", "test_c3_cash_plus_fees_is_conserved"],
    "C4": ["test_c4_cancel_returns_the_unused_fee", "test_c4_ioc_and_fok_return_the_unused_fee"],
}


def make_exchange(fee: int):
    from mini_exchange import MiniExchange

    exchange = MiniExchange(fee_per_unit=fee)
    exchange.create_account("ann", cash=1000)
    exchange.create_account("ben", asset=20)
    return exchange


def cash_of(exchange, user: str) -> tuple[int, int]:
    account = exchange.get_account(user)
    return account["cash"], account["locked_cash"]


def test_c1_constructor_and_fee_summary():
    from mini_exchange import MiniExchange

    assert MiniExchange().get_fee_summary() == {"fee_per_unit": 0, "total_fees": 0}
    assert MiniExchange(3).get_fee_summary() == {"fee_per_unit": 3, "total_fees": 0}
    for bad in (-1, 1.5, True, "2", None):
        with pytest.raises(ValueError):
            MiniExchange(fee_per_unit=bad)


def test_c1_zero_fee_changes_nothing():
    exchange = make_exchange(0)
    exchange.place_order("ben", "SELL", 90, 4)
    exchange.place_order("ann", "BUY", 100, 5)
    assert cash_of(exchange, "ann") == (540, 100)
    assert cash_of(exchange, "ben") == (360, 0)
    assert exchange.get_fee_summary()["total_fees"] == 0


def test_c2_buy_locks_price_plus_fee():
    exchange = make_exchange(2)
    exchange.place_order("ann", "BUY", 100, 3)
    assert cash_of(exchange, "ann") == (694, 306)
    assert exchange.get_fee_summary()["total_fees"] == 0
    exchange.place_order("ben", "SELL", 200, 5)
    ben = exchange.get_account("ben")
    assert (ben["asset"], ben["locked_asset"]) == (15, 5)


def test_c2_balance_check_includes_the_fee():
    exchange = make_exchange(1)
    for order_type in ("LIMIT", "IOC", "FOK"):
        with pytest.raises(ValueError):
            exchange.place_order("ann", "BUY", 100, 10, order_type=order_type)  # needs 1010
    assert cash_of(exchange, "ann") == (1000, 0)
    assert exchange.place_order("ann", "BUY", 99, 10)["order"]["order_id"] == 1  # needs exactly 1000
    assert cash_of(exchange, "ann") == (0, 1000)


def test_c3_settlement_with_price_improvement():
    exchange = make_exchange(2)
    exchange.place_order("ben", "SELL", 80, 3)
    result = exchange.place_order("ann", "BUY", 100, 5)
    assert result["trades"][0]["price"] == 80
    assert "fee" not in result["trades"][0]
    # paid 3 * (80 + 2), still locks 2 * (100 + 2)
    assert cash_of(exchange, "ann") == (1000 - 246 - 204, 204)
    assert cash_of(exchange, "ben") == (240, 0)
    # now the buyer is the resting side
    exchange.place_order("ben", "SELL", 90, 2)
    assert cash_of(exchange, "ann") == (1000 - 246 - 204, 0)
    assert cash_of(exchange, "ben") == (440, 0)
    assert exchange.get_fee_summary() == {"fee_per_unit": 2, "total_fees": 10}


def test_c3_cash_plus_fees_is_conserved():
    from mini_exchange import MiniExchange

    rng = random.Random(7)
    exchange = MiniExchange(fee_per_unit=3)
    users = ("u1", "u2", "u3")
    for user in users:
        exchange.create_account(user, cash=4000, asset=30)
    for _ in range(80):
        order = (rng.choice(users), rng.choice(("BUY", "SELL")), rng.randrange(95, 106), rng.randrange(1, 7))
        with contextlib.suppress(ValueError):
            exchange.place_order(*order, order_type=rng.choice(("LIMIT", "IOC", "FOK")))
        accounts = [exchange.get_account(user) for user in users]
        fees = exchange.get_fee_summary()["total_fees"]
        assert fees == 3 * sum(trade["quantity"] for trade in exchange.get_trades())
        assert sum(a["cash"] + a["locked_cash"] for a in accounts) + fees == 12000
        assert sum(a["asset"] + a["locked_asset"] for a in accounts) == 90
        assert min(min(a["cash"], a["locked_cash"], a["asset"], a["locked_asset"]) for a in accounts) >= 0
    assert exchange.get_fee_summary()["total_fees"] > 0


def test_c4_cancel_returns_the_unused_fee():
    exchange = make_exchange(2)
    exchange.place_order("ann", "BUY", 100, 5)
    exchange.place_order("ben", "SELL", 100, 2)
    exchange.cancel_order("ann", 1)
    assert cash_of(exchange, "ann") == (1000 - 204, 0)
    assert exchange.get_fee_summary()["total_fees"] == 4


def test_c4_ioc_and_fok_return_the_unused_fee():
    exchange = make_exchange(2)
    exchange.place_order("ben", "SELL", 90, 3)
    killed = exchange.place_order("ann", "BUY", 100, 4, order_type="FOK")
    assert killed["order"]["status"] == "EXPIRED"
    assert cash_of(exchange, "ann") == (1000, 0)
    expired = exchange.place_order("ann", "BUY", 100, 7, order_type="IOC")
    assert (expired["order"]["status"], expired["order"]["filled_qty"]) == ("EXPIRED", 3)
    assert cash_of(exchange, "ann") == (1000 - 276, 0)
    assert exchange.get_fee_summary()["total_fees"] == 6
