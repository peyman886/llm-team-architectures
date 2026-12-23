"""The text protocol between a model and the tools. It is identical in every architecture.

A reply is free text plus any number of actions. An action is one line of JSON; ``write_file`` is followed
by a fenced block with the complete file:

    I will start with the data types.
    {"action": "write_file", "path": "mini_exchange/models.py"}
    ```python
    ...
    ```
    {"action": "run_tests"}

Why not put the file inside the JSON string? Models escape quotes and newlines in long strings badly, and
one mistake loses the whole file.
"""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from teamlab.core.errors import ProtocolError

FENCE = re.compile(r"^\s*(`{3,}|~{3,})\s*([\w.+-]*)\s*$")
ACTION_LINE = re.compile(r'^\s*\{\s*"action"\s*:')


@dataclass(frozen=True)
class WriteFile:
    """Replace one file with new content."""

    path: str
    content: str


@dataclass(frozen=True)
class RunTests:
    """Run the public tests of the current phase."""


@dataclass(frozen=True)
class InspectContract:
    """Check the public signatures of ``MiniExchange`` without running the code."""


@dataclass(frozen=True)
class Finish:
    """Declare the job done."""


Action = WriteFile | RunTests | InspectContract | Finish

SIMPLE_ACTIONS: dict[str, Action] = {
    "run_tests": RunTests(),
    "inspect_contract": InspectContract(),
    "finish": Finish(),
}
ALL_TOOLS = frozenset({"write_file", *SIMPLE_ACTIONS})
WRITE_ONLY = frozenset({"write_file"})


@dataclass(frozen=True)
class Reply:
    """A parsed model reply: what it said and what it wants to do."""

    text: str
    actions: tuple[Action, ...]

    def files(self) -> dict[str, str]:
        """Content of every file the reply writes, by path."""
        return {a.path: a.content for a in self.actions if isinstance(a, WriteFile)}


def parse_reply(raw: str) -> Reply:
    """Split a raw model reply into text and actions, or raise ``ProtocolError`` with a helpful message."""
    lines = raw.splitlines()
    text: list[str] = []
    actions: list[Action] = []
    i = 0
    while i < len(lines):
        if ACTION_LINE.match(lines[i]):
            header = _parse_header(lines[i])
            if header["action"] == "write_file":
                content, i = _read_block(lines, i + 1, path=_path_of(header))
                actions.append(WriteFile(_path_of(header), content))
                continue
            actions.append(_simple_action(header))
        elif not _is_fence_around_action(lines, i):
            text.append(lines[i])
        i += 1
    return Reply("\n".join(text).strip(), tuple(actions))


def describe(actions: Sequence[Action]) -> str:
    """One-line summary of actions, used in an agent's memory instead of full file contents."""
    names = [f"write_file({a.path})" if isinstance(a, WriteFile) else tool_name(a) for a in actions]
    return ", ".join(names) or "no action"


def tool_name(action: Action) -> str:
    """The name of the tool as the model writes it."""
    if isinstance(action, WriteFile):
        return "write_file"
    return next(name for name, known in SIMPLE_ACTIONS.items() if known == action)


def _parse_header(line: str) -> dict[str, Any]:
    try:
        header = json.loads(line)
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"This action line is not valid JSON ({exc.msg}): {line.strip()[:120]}") from exc
    return dict(header)


def _path_of(header: dict[str, Any]) -> str:
    path = header.get("path")
    if not isinstance(path, str) or not path.strip():
        raise ProtocolError('write_file needs a "path", for example {"action": "write_file", "path": "..."}')
    return path.strip()


def _simple_action(header: dict[str, Any]) -> Action:
    name = header["action"]
    if name not in SIMPLE_ACTIONS:
        allowed = ", ".join(["write_file", *SIMPLE_ACTIONS])
        raise ProtocolError(f"Unknown action {name!r}. Allowed actions: {allowed}.")
    return SIMPLE_ACTIONS[name]


def _read_block(lines: list[str], start: int, path: str) -> tuple[str, int]:
    """Read the fenced block that must follow a write_file line; return its content and the next index."""
    while start < len(lines) and not lines[start].strip():
        start += 1
    opening = FENCE.match(lines[start]) if start < len(lines) else None
    if opening is None:
        raise ProtocolError(
            f"write_file for {path} must be followed directly by a fenced block with the file."
        )
    marker = opening.group(1)
    # The action line may sit in its own ```json fence; then this fence only closes that one.
    if not opening.group(2) and start + 1 < len(lines) and _next_opens_block(lines, start + 1):
        return _read_block(lines, start + 1, path)
    for end in range(start + 1, len(lines)):
        if lines[end].strip() == marker:
            return "\n".join(lines[start + 1 : end]).rstrip() + "\n", end + 1
    raise ProtocolError(
        f"The block for {path} was never closed. The reply was probably cut off: send fewer files per reply."
    )


def _next_opens_block(lines: list[str], start: int) -> bool:
    """True when the next non-empty line opens a language-tagged block."""
    for line in lines[start:]:
        if line.strip():
            fence = FENCE.match(line)
            return fence is not None and bool(fence.group(2))
    return False


def _is_fence_around_action(lines: list[str], i: int) -> bool:
    """Drop the ```json fences some models wrap around an action line; they are noise, not text."""
    if not FENCE.match(lines[i]):
        return False
    before = lines[i - 1] if i > 0 else ""
    after = lines[i + 1] if i + 1 < len(lines) else ""
    return bool(ACTION_LINE.match(before) or ACTION_LINE.match(after))
