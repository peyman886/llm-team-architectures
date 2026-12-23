"""Check what the trading fee does to the conservation of cash, with random order sequences.

    uv run python scripts/check_fee_conservation.py

Every finished run of the trading fee experiment plays the same 200 random markets. After each market two laws
are checked:

* old law:  the cash of all users is constant
* new law:  the cash of all users plus the collected fees is constant

The script only reads the results and calls the public methods of the packages; it changes no file.
"""

from __future__ import annotations

import importlib
import random
import sys
from pathlib import Path
from typing import Any

RUNS = Path(__file__).resolve().parents[1] / "experiments" / "trading-fee" / "runs"
USERS = ("ali", "mina", "omid")
MARKETS = 200
STEPS = 40
START_CASH, START_ASSET = 5000, 50


def load_exchange_class(run: Path) -> Any:
    """Import ``mini_exchange`` from one run; the package of the previous run is forgotten first."""
    for name in [n for n in sys.modules if n.split(".")[0] == "mini_exchange"]:
        del sys.modules[name]
    importlib.invalidate_caches()
    sys.path.insert(0, str(run))
    try:
        return importlib.import_module("mini_exchange").MiniExchange
    finally:
        sys.path.remove(str(run))


def play_market(exchange: Any, rng: random.Random) -> None:
    """Send random orders and cancellations; refused requests are part of the game."""
    orders: list[tuple[str, int]] = []
    for _ in range(STEPS):
        try:
            if orders and rng.random() < 0.25:
                exchange.cancel_order(*rng.choice(orders))
                continue
            user = rng.choice(USERS)
            result = exchange.place_order(
                user,
                rng.choice(["BUY", "SELL"]),
                price=rng.randint(95, 105),
                quantity=rng.randint(1, 6),
                order_type=rng.choice(["LIMIT", "LIMIT", "IOC", "FOK"]),
            )
            orders.append((user, result["order"]["order_id"]))
        except (ValueError, PermissionError):
            continue


def total(exchange: Any, field: str) -> int:
    accounts = [exchange.get_account(user) for user in USERS]
    return sum(account[field] + account[f"locked_{field}"] for account in accounts)


def check(run: Path) -> str:
    exchange_class = load_exchange_class(run)
    old_law = new_law = assets = fees = 0
    for seed in range(MARKETS):
        rng = random.Random(seed)
        exchange = exchange_class(fee_per_unit=rng.choice([1, 2, 3]))
        for user in USERS:
            exchange.create_account(user, cash=START_CASH, asset=START_ASSET)
        play_market(exchange, rng)
        collected = exchange.get_fee_summary()["total_fees"]
        fees += collected
        old_law += total(exchange, "cash") != START_CASH * len(USERS)
        new_law += total(exchange, "cash") + collected != START_CASH * len(USERS)
        assets += total(exchange, "asset") != START_ASSET * len(USERS)
    return (
        f"{run.name}: old law broken in {old_law}, new law in {new_law}, asset law in {assets} "
        f"of {MARKETS} markets; fees collected {fees}"
    )


def main() -> None:
    sys.dont_write_bytecode = True  # the result folders stay untouched
    for run in sorted(RUNS.iterdir()):
        print(check(run))


if __name__ == "__main__":
    main()
