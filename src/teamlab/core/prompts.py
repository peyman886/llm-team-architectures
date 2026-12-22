"""Prompt files and the small helpers that assemble a briefing from sections."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

from teamlab.core.workbench import FileView

PROMPT_DIR = Path(__file__).resolve().parents[1] / "prompts"


def load_prompt(name: str) -> str:
    return (PROMPT_DIR / f"{name}.md").read_text(encoding="utf-8").strip()


def system_prompt(role: str) -> str:
    """Role text plus the action format. The format file is the same for every role and architecture."""
    return f"{load_prompt(role)}\n\n{load_prompt('protocol')}"


def section(title: str, body: str) -> str:
    return f"## {title}\n\n{body.strip()}"


def briefing(*sections: str | None) -> str:
    """Join the sections that apply; ``None`` marks a section that does not."""
    return "\n\n".join(s for s in sections if s)


def render_files(files: Iterable[FileView]) -> str:
    blocks = [f"### {f.path} (version {f.version})\n```\n{f.content.rstrip()}\n```" for f in files]
    return "\n\n".join(blocks) or "(no files yet)"
