"""Command line: ``uv run teamlab <command>``."""

from __future__ import annotations

import argparse
import shutil

from teamlab.evaluation.report_data import evaluate_experiment
from teamlab.experiments.plan import Experiment, RunSpec
from teamlab.experiments.runner import ExperimentRunner


def main() -> None:
    parser = argparse.ArgumentParser(prog="teamlab", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run", help="execute the runs of an experiment in their declared order")
    run.add_argument("experiment", help="name of a file in configs/experiments, without .yaml")
    run.add_argument("run_ids", nargs="*", help="only these runs, for example s1_A_t1")
    run.add_argument("--overwrite", action="store_true", help="replace the result of an earlier run")

    evaluate = commands.add_parser("evaluate", help="compute the metrics with the course evaluator")
    evaluate.add_argument("experiment")

    args = parser.parse_args()
    experiment = Experiment.load(args.experiment)
    if args.command == "run":
        _run(experiment, args.run_ids, args.overwrite)
    else:
        for path in evaluate_experiment(experiment):
            print(f"wrote {path}")


def _run(experiment: Experiment, run_ids: list[str], overwrite: bool) -> None:
    specs = [RunSpec.parse(run_id) for run_id in run_ids] or list(experiment.run_order)
    runner = ExperimentRunner(experiment)
    for spec in specs:
        workspace = experiment.runs_dir / spec.run_id
        if workspace.exists():
            if not overwrite:
                print(f"{spec.run_id}: skipped, already done")
                continue
            shutil.rmtree(workspace)
        print(f"{spec.run_id}: running ...", flush=True)
        print(f"{spec.run_id}: {runner.run(spec)}", flush=True)


if __name__ == "__main__":
    main()
