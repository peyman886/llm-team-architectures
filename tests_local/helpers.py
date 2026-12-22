"""Builders for scripted model replies. The file contents are meaningless stubs, not engine code."""

from __future__ import annotations

import json

from teamlab.core.workbench import PACKAGE_FILES

MODELS, ORDERBOOK, EXCHANGE, INIT = PACKAGE_FILES
METHODS = {
    "create_account": "self, user_id, cash=0, asset=0",
    "place_order": 'self, user_id, side, price, quantity, order_type="LIMIT"',
    "cancel_order": "self, user_id, order_id",
    "get_account": "self, user_id",
    "get_order": "self, order_id",
    "get_orderbook": "self",
    "get_trades": "self",
}
GOOD_EXCHANGE = "READY = True\n\nclass MiniExchange:\n" + "".join(
    f"    def {name}({args}): ...\n" for name, args in METHODS.items()
)
BAD_EXCHANGE = GOOD_EXCHANGE.replace("READY = True", "READY = False")


def write(path: str, content: str) -> str:
    return f"{json.dumps({'action': 'write_file', 'path': path})}\n```\n{content.rstrip()}\n```\n"


def act(name: str) -> str:
    return json.dumps({"action": name}) + "\n"


def contract(version: int = 1) -> str:
    modules = {path: {"exports": []} for path in PACKAGE_FILES}
    body = {"version": version, "modules": modules, "error_mapping": [], "change_log": []}
    return write("design_contract.json", json.dumps(body))


def engineer1() -> str:
    return write(MODELS, "A = 1") + write(ORDERBOOK, "B = 1")


def engineer2(exchange: str = GOOD_EXCHANGE) -> str:
    return write(EXCHANGE, exchange) + write(INIT, "from .exchange import MiniExchange")


def diagnosis(suspect: str = EXCHANGE, contract_issue: bool = False) -> str:
    failure = {"test": "test_base", "error": "assert", "suspect_file": suspect, "diagnosis": "READY is False"}
    body = {"summary": "not ready", "failures": [failure], "contract_issue": contract_issue}
    return write("test_report.json", json.dumps(body))
