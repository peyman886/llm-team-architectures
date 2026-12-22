"""The only door between our code and the course starter kit.

``starter_kit/`` is owned by the course and stays byte-for-byte unmodified. Every other module imports the
toolkit from here, so there is a single place that knows where the kit lives.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
STARTER_KIT = PROJECT_ROOT / "starter_kit"
PUBLIC_TESTS = STARTER_KIT / "tests_public"
BASE_SPEC = STARTER_KIT / "SPEC_COMPACT.md"
CHANGE_SPEC = STARTER_KIT / "CHANGE_SPEC.md"

if str(STARTER_KIT) not in sys.path:
    sys.path.insert(0, str(STARTER_KIT))

from evaluate import evaluate_all  # noqa: E402  (the path must be set first)
from toolkit import (  # noqa: E402
    BudgetedLLMClient,
    BudgetExceededError,
    LLMAPIError,
    MockLLMClient,
    TraceLogger,
    WorkspaceTools,
)

__all__ = [
    "BASE_SPEC",
    "CHANGE_SPEC",
    "PROJECT_ROOT",
    "PUBLIC_TESTS",
    "STARTER_KIT",
    "BudgetExceededError",
    "BudgetedLLMClient",
    "LLMAPIError",
    "MockLLMClient",
    "TraceLogger",
    "WorkspaceTools",
    "evaluate_all",
]
