"""Exceptions with a meaning for the run loop."""

from __future__ import annotations


class ProtocolError(ValueError):
    """The model's reply does not follow the action format. The agent is told why and may retry."""


class StopRun(Exception):
    """Ends the run cleanly. ``reason`` is written to the ``run_end`` event of the trace."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail
