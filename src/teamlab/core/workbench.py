"""Executes actions with the course tools and remembers what the team knows about the workspace.

Agents never touch the file system. Everything goes through ``WorkspaceTools``, which writes the trace and
enforces the ownership lock.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from typing import Any

from teamlab.core.actions import ALL_TOOLS, Action, Finish, InspectContract, RunTests, WriteFile, tool_name
from teamlab.core.guards import LoopGuard
from teamlab.harness import TraceLogger, WorkspaceTools

PACKAGE_FILES = (
    "mini_exchange/models.py",
    "mini_exchange/orderbook.py",
    "mini_exchange/exchange.py",
    "mini_exchange/__init__.py",
)


@dataclass(frozen=True)
class FileView:
    """One workspace file as an agent sees it."""

    path: str
    version: int
    content: str


@dataclass(frozen=True)
class TestOutcome:
    """Result of one run of the public tests."""

    ok: bool
    passed: int
    failed: int
    errors: int
    output: str

    @property
    def headline(self) -> str:
        verdict = "ALL GREEN" if self.ok else "FAILING"
        return f"{verdict}: {self.passed} passed, {self.failed} failed, {self.errors} errors"


class Workbench:
    """The shared desk of the team: files, tests and the definition of done."""

    def __init__(self, tools: WorkspaceTools, trace: TraceLogger, phase: str, loop_guard: LoopGuard) -> None:
        self._tools = tools
        self._trace = trace
        self._loop_guard = loop_guard
        self._written: dict[str, str] = {}  # last content saved per path, to recognise no-op writes
        self._step_changed_files = False
        self.phase = phase
        self.last_test: TestOutcome | None = None
        self.finished = False

    @property
    def is_green(self) -> bool:
        """Definition of done, equal for all architectures: tests pass and nothing changed since."""
        return self.last_test is not None and self.last_test.ok

    def execute(
        self, agent_id: str, actions: Sequence[Action], tools: Collection[str] = ALL_TOOLS
    ) -> list[str]:
        """Run one step (all actions of one reply, in order) and return one observation per action.

        ``tools`` are the tools of the agent's role. Other actions are refused and logged.
        """
        self._step_changed_files = False
        observations = [
            self._dispatch(agent_id, action) if tool_name(action) in tools else self._refuse(agent_id, action)
            for action in actions
        ]
        self._loop_guard.record(actions, self._step_changed_files)
        return observations

    def read(self, agent_id: str, paths: Collection[str] | None = None) -> list[FileView]:
        """Current content of the given files (default: all). Missing files are skipped."""
        existing = self._tools.files_list(agent_id=agent_id)
        wanted = existing if paths is None else [p for p in existing if p in paths]
        views = []
        for path in wanted:
            result = self._tools.file_read(path, agent_id=agent_id)
            views.append(FileView(path, result["version"], result["content"]))
        return views

    def run_tests(self, agent_id: str) -> TestOutcome:
        result = self._tools.run_public_tests(phase=self.phase, agent_id=agent_id)
        self.last_test = TestOutcome(
            result["ok"], result["passed"], result["failed"], result["errors"], result["output"]
        )
        return self.last_test

    def inspect_contract(self, agent_id: str) -> dict[str, Any]:
        return dict(self._tools.contract_inspect(agent_id=agent_id))

    def write(self, agent_id: str, path: str, content: str) -> str:
        """Save a file on behalf of ``agent_id``; the ownership rules apply as for a write action."""
        try:
            result = self._tools.file_write(agent_id, path, content)
        except PermissionError as exc:  # the toolkit refuses the path but does not log it
            self._trace.log(
                "tool_call",
                agent_id=agent_id,
                status="rejected",
                payload={"tool": "file_write", "path": path, "error": "PATH_OUTSIDE_WORKSPACE"},
            )
            return f"write_file({path}) -> REJECTED: {exc}"
        if not result["ok"]:
            return f"write_file({path}) -> REJECTED: {result['error']}. You do not own this file."
        if self._written.get(path) == content:
            return (
                f"write_file({path}) -> version {result['version']}, but the content is identical to before."
            )
        self._written[path] = content
        self._step_changed_files = True
        if path.endswith(".py"):
            self.last_test = None  # an old test result says nothing about new code
        return f"write_file({path}) -> saved as version {result['version']}"

    def grant(self, path: str, agent_id: str) -> None:
        """Make ``agent_id`` the only owner of ``path`` (guarded mode; used for dynamic task allocation)."""
        self._tools.owner_map[path] = {agent_id}
        self._trace.log("ownership_granted", agent_id=agent_id, payload={"path": path})

    # --- one handler per action -----------------------------------------------------------------------

    def _dispatch(self, agent_id: str, action: Action) -> str:
        match action:
            case WriteFile(path, content):
                return self.write(agent_id, path, content)
            case RunTests():
                outcome = self.run_tests(agent_id)
                return f"run_tests -> {outcome.headline}\n{outcome.output if not outcome.ok else ''}".strip()
            case InspectContract():
                return f"inspect_contract -> {self.inspect_contract(agent_id)}"
            case Finish():
                return self._finish()

    def _refuse(self, agent_id: str, action: Action) -> str:
        payload = {"tool": tool_name(action), "error": "NOT_IN_ROLE"}
        self._trace.log("tool_call", agent_id=agent_id, status="rejected", payload=payload)
        return f"{tool_name(action)} -> REJECTED: this tool does not belong to your role."

    def _finish(self) -> str:
        if self.is_green:
            self.finished = True
            return "finish -> accepted"
        return "finish -> REJECTED: run_tests must be all green after the last file change."
