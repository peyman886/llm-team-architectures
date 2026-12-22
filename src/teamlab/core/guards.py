"""Detects an agent team that is going in circles."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from teamlab.core.actions import Action, WriteFile, describe
from teamlab.core.errors import StopRun


class LoopGuard:
    """Stops the run after ``limit`` consecutive steps that repeat the same actions and change nothing."""

    def __init__(self, limit: int = 3) -> None:
        self._limit = limit
        self._last_signature: str | None = None
        self._repeats = 0

    def record(self, actions: Sequence[Action], changed_files: bool) -> None:
        """Register one executed step. Steps without actions (pure discussion) are ignored."""
        if not actions:
            return
        signature = self._signature(actions)
        if changed_files or signature != self._last_signature:
            self._repeats = 1
        else:
            self._repeats += 1
        self._last_signature = signature
        if self._repeats >= self._limit:
            raise StopRun("repetitive_loop", f"{self._repeats} identical steps: {describe(actions)}")

    @staticmethod
    def _signature(actions: Sequence[Action]) -> str:
        digest = hashlib.sha256(describe(actions).encode())
        for action in actions:
            if isinstance(action, WriteFile):
                digest.update(action.content.encode())
        return digest.hexdigest()
