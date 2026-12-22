"""The structured artifacts of the SOP pipeline: what must be in them and how they are checked."""

from __future__ import annotations

import json
import re
from typing import Any

from teamlab.core.actions import Reply
from teamlab.core.errors import ProtocolError
from teamlab.core.workbench import PACKAGE_FILES, TestOutcome

CONTRACT = "design_contract.json"
REPORT = "test_report.json"


def check_contract(reply: Reply) -> None:
    """The contract must be valid JSON and describe every module of the package."""
    contract = _json_file(reply, CONTRACT)
    modules = contract.get("modules")
    if not isinstance(modules, dict):
        raise ProtocolError(f'{CONTRACT} needs an object "modules" with one entry per file.')
    missing = [path for path in PACKAGE_FILES if path not in modules]
    if missing:
        raise ProtocolError(f'"modules" does not describe: {", ".join(missing)}.')
    if "error_mapping" not in contract:
        raise ProtocolError(f'{CONTRACT} needs "error_mapping" (which rule raises which exception).')


def check_diagnosis(reply: Reply) -> None:
    """The QA report must name a suspected file for every failure."""
    report = _json_file(reply, REPORT)
    failures = report.get("failures")
    if not isinstance(failures, list) or not failures:
        raise ProtocolError(f'{REPORT} needs a non-empty list "failures".')
    for failure in failures:
        if not isinstance(failure, dict) or failure.get("suspect_file") not in PACKAGE_FILES:
            raise ProtocolError(f'Every failure needs "suspect_file", one of: {", ".join(PACKAGE_FILES)}.')
    if not isinstance(report.get("contract_issue"), bool):
        raise ProtocolError(f'{REPORT} needs "contract_issue": true or false.')


def merge_report(outcome: TestOutcome, contract: dict[str, Any], diagnosis: dict[str, Any]) -> dict[str, Any]:
    """Facts come from the tools, the interpretation from the model. The model cannot change the facts."""
    return {
        "verdict": "pass" if outcome.ok and contract["ok"] else "fail",
        "passed": outcome.passed,
        "failed": outcome.failed,
        "errors": outcome.errors,
        "contract_ok": contract["ok"],
        "contract_issue": diagnosis.get("contract_issue", False),
        "summary": diagnosis.get("summary", ""),
        "failures": diagnosis.get("failures", []),
        "evidence": "" if outcome.ok else outcome.output[-1500:],
    }


def suspect_from_traceback(output: str, default: str) -> str:
    """The package file that appears last in the pytest traceback is the closest to the error."""
    seen = re.findall(r"mini_exchange[\\/](models|orderbook|exchange|__init__)\.py", output)
    return f"mini_exchange/{seen[-1]}.py" if seen else default


def _json_file(reply: Reply, path: str) -> dict[str, Any]:
    content = reply.files().get(path)
    if content is None:
        raise ProtocolError(f"Your reply must write {path}.")
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ProtocolError(f"{path} must contain a JSON object.")
    return data
