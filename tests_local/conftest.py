"""Shared fixtures: a complete team context on a temporary folder with a scripted (mock) model."""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from teamlab.architectures import ARCHITECTURES, Architecture, TeamContext
from teamlab.core.guards import LoopGuard
from teamlab.core.workbench import Workbench
from teamlab.harness import MockLLMClient, TraceLogger, WorkspaceTools
from teamlab.llm.gateway import LLMGateway


@dataclass
class Lab:
    """A team, its workspace and its trace."""

    team: Architecture
    workbench: Workbench
    workspace: Path
    log: Path

    def events(self, event_type: str | None = None) -> list[dict]:
        records = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        return [r for r in records if event_type in (None, r["event_type"])]


@pytest.fixture
def lab(tmp_path: Path) -> Callable[..., Lab]:
    def build(architecture: str, replies: list, *, change: bool = False, **client_options) -> Lab:
        team_class = ARCHITECTURES[architecture]
        workspace, log = tmp_path / "ws", tmp_path / "run.jsonl"
        trace = TraceLogger(log, "run", 1, architecture, 1)
        tools = WorkspaceTools(
            workspace, trace, stub_tests(tmp_path), mode=team_class.mode, owner_map=team_class.owner_map
        )
        workbench = Workbench(tools, trace, "change" if change else "base", LoopGuard())
        client = MockLLMClient(trace, replies, **client_options)
        context = TeamContext(
            llm=LLMGateway(client, sleep=lambda seconds: None),
            workbench=workbench,
            trace=trace,
            base_spec="(specification)",
            change_spec="(change request)" if change else None,
        )
        return Lab(team_class(context), workbench, workspace, log)

    return build


def stub_tests(folder: Path) -> Path:
    """A tiny public test suite, so that these tests check the orchestrator and never the engine."""
    tests = folder / "tests_public"
    tests.mkdir()
    body = "from mini_exchange.exchange import READY\n\ndef test_{0}():\n    assert READY\n"
    for phase in ("base", "change"):
        (tests / f"test_{phase}_public.py").write_text(body.format(phase), encoding="utf-8")
    return tests
