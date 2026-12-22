"""Our own extra tests for the IOC and FOK change. The agents never see them."""

from __future__ import annotations

import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

TEST_WEIGHTS: dict[str, float] = {
    "test_ioc_sell_returns_the_unsold_assets": 1.0,
    "test_ioc_buy_refunds_improvement_and_remainder": 1.0,
    "test_fok_counts_only_compatible_prices": 1.0,
    "test_fok_counts_only_the_remaining_quantity": 1.0,
    "test_fok_sell_fills_over_several_bids": 1.0,
    "test_killed_fok_still_needs_the_balance": 1.0,
    "test_killed_orders_consume_one_id_and_stay_readable": 1.0,
    "test_new_types_are_case_sensitive": 1.0,
    "test_random_mixed_orders_keep_all_invariants": 2.0,
}


@pytest.fixture
def exchange():
    from mini_exchange import MiniExchange

    return MiniExchange()


def test_ioc_sell_returns_the_unsold_assets(exchange):
    exchange.create_account("ann", cash=1000)
    exchange.create_account("ben", asset=10)
    exchange.place_order("ann", "BUY", 100, 3)
    order = exchange.place_order("ben", "SELL", 90, 8, order_type="IOC")["order"]
    assert (order["status"], order["filled_qty"], order["remaining_qty"]) == ("EXPIRED", 3, 5)
    ben = exchange.get_account("ben")
    assert (ben["cash"], ben["asset"], ben["locked_asset"]) == (300, 7, 0)
    assert exchange.get_orderbook() == {"bids": [], "asks": []}


def test_ioc_buy_refunds_improvement_and_remainder(exchange):
    exchange.create_account("ann", cash=1000)
    exchange.create_account("ben", asset=10)
    exchange.place_order("ben", "SELL", 70, 2)
    exchange.place_order("ben", "SELL", 90, 2)
    exchange.place_order("ben", "SELL", 101, 2)
    order = exchange.place_order("ann", "BUY", 100, 10, order_type="IOC")["order"]
    assert (order["status"], order["filled_qty"]) == ("EXPIRED", 4)
    ann = exchange.get_account("ann")
    assert (ann["cash"], ann["locked_cash"], ann["asset"]) == (1000 - 140 - 180, 0, 4)


def test_fok_counts_only_compatible_prices(exchange):
    exchange.create_account("ann", cash=5000)
    exchange.create_account("ben", asset=20)
    exchange.place_order("ben", "SELL", 100, 3)
    exchange.place_order("ben", "SELL", 110, 5)
    before = (exchange.get_account("ann"), exchange.get_account("ben"), exchange.get_orderbook())
    result = exchange.place_order("ann", "BUY", 105, 4, order_type="FOK")
    assert (result["order"]["status"], result["trades"]) == ("EXPIRED", [])
    assert (exchange.get_account("ann"), exchange.get_account("ben"), exchange.get_orderbook()) == before
    assert exchange.place_order("ann", "BUY", 110, 4, order_type="FOK")["order"]["status"] == "FILLED"


def test_fok_counts_only_the_remaining_quantity(exchange):
    exchange.create_account("ann", cash=5000)
    exchange.create_account("ben", asset=20)
    exchange.place_order("ben", "SELL", 100, 5)
    exchange.place_order("ann", "BUY", 100, 3)
    # the resting order was 5, but only 2 are left
    assert exchange.place_order("ann", "BUY", 100, 3, order_type="FOK")["order"]["status"] == "EXPIRED"
    assert exchange.place_order("ann", "BUY", 100, 2, order_type="FOK")["order"]["status"] == "FILLED"


def test_fok_sell_fills_over_several_bids(exchange):
    exchange.create_account("ann", cash=5000)
    exchange.create_account("ben", asset=6)
    exchange.place_order("ann", "BUY", 90, 3)
    exchange.place_order("ann", "BUY", 100, 3)
    result = exchange.place_order("ben", "SELL", 90, 6, order_type="FOK")
    assert [(t["price"], t["quantity"]) for t in result["trades"]] == [(100, 3), (90, 3)]
    ben = exchange.get_account("ben")
    assert (result["order"]["status"], ben["cash"], ben["locked_asset"]) == ("FILLED", 570, 0)


def test_killed_fok_still_needs_the_balance(exchange):
    exchange.create_account("ann", cash=100)
    with pytest.raises(ValueError):
        exchange.place_order("ann", "BUY", 100, 2, order_type="FOK")
    with pytest.raises(ValueError):
        exchange.place_order("ann", "SELL", 100, 1, order_type="FOK")
    assert exchange.place_order("ann", "BUY", 100, 1, order_type="FOK")["order"]["order_id"] == 1


def test_killed_orders_consume_one_id_and_stay_readable(exchange):
    exchange.create_account("ann", cash=1000)
    exchange.place_order("ann", "BUY", 10, 5, order_type="FOK")
    exchange.place_order("ann", "BUY", 10, 5, order_type="IOC")
    assert exchange.place_order("ann", "BUY", 10, 5)["order"]["order_id"] == 3
    for order_id, order_type in ((1, "FOK"), (2, "IOC")):
        order = exchange.get_order(order_id)
        assert (order["order_type"], order["status"], order["remaining_qty"]) == (order_type, "EXPIRED", 5)
    assert exchange.get_account("ann")["locked_cash"] == 50


def test_new_types_are_case_sensitive(exchange):
    exchange.create_account("ann", cash=1000)
    for bad in ("ioc", "fok", "EXPIRED", "MARKET"):
        with pytest.raises(ValueError):
            exchange.place_order("ann", "BUY", 10, 1, order_type=bad)


def test_random_mixed_orders_keep_all_invariants():
    from mini_exchange import MiniExchange
    from test_base_hidden import play_and_check

    for seed in range(8):
        play_and_check(MiniExchange(), random.Random(100 + seed), ("LIMIT", "IOC", "FOK"))
