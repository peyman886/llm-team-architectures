"""Runs the unmodified course evaluator on an experiment and writes its result files.

Two result files per experiment:

* ``metrics_summary.json``  public tests only; reproducible with the course command from the README
* ``metrics_hidden.json``   public tests plus our own extra tests, which the agents never saw
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Any

from teamlab.experiments.plan import Experiment
from teamlab.harness import PROJECT_ROOT, PUBLIC_TESTS
from teamlab.harness import STARTER_KIT as _STARTER_KIT  # importing harness puts the kit on sys.path

EXTRA_TESTS = PROJECT_ROOT / "tests_extra"


def evaluate_experiment(experiment: Experiment) -> list[Path]:
    """Compute all metrics of an experiment and return the files that were written."""
    if experiment.source_dir != experiment.runs_dir:
        report = _evaluate_against_source(experiment)
        return [_write(experiment.output_dir / "metrics_summary.json", report)]
    written = [_write(experiment.output_dir / "metrics_summary.json", _evaluate(experiment, hidden=None))]
    if experiment.tests_dir == PUBLIC_TESTS:
        hidden = _evaluate(experiment, hidden=EXTRA_TESTS)
        written.append(_write(experiment.output_dir / "metrics_hidden.json", hidden))
    return written


def _evaluate(experiment: Experiment, hidden: Path | None) -> dict[str, Any]:
    from evaluate import evaluate_all  # the course module, found through teamlab.harness

    return dict(evaluate_all(experiment.runs_dir, experiment.logs_dir, experiment.tests_dir, hidden))


def _evaluate_against_source(experiment: Experiment) -> dict[str, Any]:
    """Evaluate change runs whose starting point lives in another experiment.

    The course evaluator pairs ``s2_X_t1`` with ``s1_X_t1`` to measure regressions. We give it a temporary
    folder in which the starting workspaces carry the ``s1`` names, then drop those helper entries.
    """
    from evaluate import evaluate_all

    with tempfile.TemporaryDirectory() as temp:
        runs = Path(temp)
        for spec in experiment.run_order:
            finished = experiment.runs_dir / spec.run_id
            if finished.exists():
                shutil.copytree(finished, runs / spec.run_id)
                before = runs / f"s1_{spec.architecture}_t{spec.trial}"
                shutil.copytree(experiment.source_workspace(spec), before)
        report = dict(evaluate_all(runs, experiment.logs_dir, experiment.tests_dir, None))
    for section in ("summary", "per_run"):
        report[section] = {key: value for key, value in report[section].items() if key.startswith("s2_")}
    return report


def _write(path: Path, report: dict[str, Any]) -> Path:
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


assert _STARTER_KIT.is_dir(), "the course starter kit is missing"
