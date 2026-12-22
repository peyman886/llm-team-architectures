"""Formal handoffs between agents (used by the structured architectures).

A handoff transfers responsibility for one *versioned* artifact. The sender logs ``handoff`` and the
receiver logs ``handoff_ack`` with the same version when it starts working.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from teamlab.core.workbench import Workbench
from teamlab.harness import TraceLogger


@dataclass(frozen=True)
class Handoff:
    sender: str
    receiver: str
    artifact: str
    version: int
    note: str = ""


class HandoffDesk:
    """Keeps the handoffs that were sent but not yet accepted."""

    def __init__(self, trace: TraceLogger, workbench: Workbench) -> None:
        self._trace = trace
        self._workbench = workbench
        self._pending: dict[str, list[Handoff]] = defaultdict(list)

    def send(self, sender: str, receiver: str, artifact: str, note: str = "") -> None:
        """Hand the current version of ``artifact`` to ``receiver``. A missing artifact cannot be sent."""
        views = self._workbench.read(sender, [artifact])
        if not views:
            return
        handoff = Handoff(sender, receiver, artifact, views[0].version, note)
        self._trace.log_handoff(sender, receiver, artifact, handoff.version, note)
        self._pending[receiver].append(handoff)

    def accept(self, receiver: str) -> list[Handoff]:
        """Acknowledge everything waiting for ``receiver``."""
        accepted = self._pending.pop(receiver, [])
        for handoff in accepted:
            self._trace.log_handoff_ack(receiver, handoff.sender, handoff.artifact, handoff.version)
        return accepted
