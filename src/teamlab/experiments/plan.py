"""Reads an experiment definition from ``configs/experiments`` and expands it to concrete runs."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from teamlab.harness import BASE_SPEC, CHANGE_SPEC, PROJECT_ROOT, PUBLIC_TESTS

EXPERIMENT_DIR = PROJECT_ROOT / "configs" / "experiments"
RUN_ID = re.compile(r"s([12])_([A-Z][A-Z0-9-]*)_t(\d+)")


@dataclass(frozen=True)
class Limits:
    """Optional caps. They are equal for all architectures within one scenario."""

    max_calls: int | None = None
    max_total_tokens: int | None = None


@dataclass(frozen=True)
class RunSpec:
    """One run, fully determined by its id: ``s<scenario>_<architecture>_t<trial>``."""

    run_id: str
    scenario: int
    architecture: str
    trial: int

    @classmethod
    def parse(cls, run_id: str) -> RunSpec:
        match = RUN_ID.fullmatch(run_id)
        if match is None:
            raise ValueError(f"Not a run id: {run_id!r} (expected for example s1_A_t1)")
        return cls(run_id, int(match[1]), match[2], int(match[3]))


@dataclass(frozen=True)
class Experiment:
    """A set of runs that share one model profile, one harness and one set of limits."""

    name: str
    title: str
    profile: str
    output_dir: Path
    source_dir: Path  # where the change scenario finds the finished base workspaces
    base_spec: Path
    change_spec: Path
    tests_dir: Path
    seeds: dict[int, int]
    limits: dict[int, Limits]  # by scenario
    run_order: tuple[RunSpec, ...]
    source_team: str = ""  # for example "s1_C": every change run continues from the result of this team

    @property
    def runs_dir(self) -> Path:
        return self.output_dir / "runs"

    @property
    def logs_dir(self) -> Path:
        return self.output_dir / "logs"

    def source_workspace(self, spec: RunSpec) -> Path:
        """The base workspace that a change run continues from (same trial, normally the same team)."""
        if self.source_team:
            return self.source_dir / f"{self.source_team}_t{spec.trial}"
        prefix = "s1" if self.source_dir == self.runs_dir else "s2"
        return self.source_dir / f"{prefix}_{spec.architecture}_t{spec.trial}"

    @classmethod
    def load(cls, name: str) -> Experiment:
        data: dict[str, Any] = yaml.safe_load((EXPERIMENT_DIR / f"{name}.yaml").read_text(encoding="utf-8"))
        output_dir = PROJECT_ROOT / data["output_dir"]
        return cls(
            name=name,
            title=data["title"],
            profile=data["profile"],
            output_dir=output_dir,
            source_dir=PROJECT_ROOT / data["source_dir"] if "source_dir" in data else output_dir / "runs",
            base_spec=PROJECT_ROOT / data["base_spec"] if "base_spec" in data else BASE_SPEC,
            change_spec=PROJECT_ROOT / data["change_spec"] if "change_spec" in data else CHANGE_SPEC,
            tests_dir=PROJECT_ROOT / data["tests_dir"] if "tests_dir" in data else PUBLIC_TESTS,
            seeds={int(trial): seed for trial, seed in data["seeds"].items()},
            limits={int(scenario): Limits(**caps) for scenario, caps in data["limits"].items()},
            run_order=tuple(RunSpec.parse(run_id) for run_id in data["run_order"]),
            source_team=data.get("source_team", ""),
        )
