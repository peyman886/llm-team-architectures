"""Executes one run: prepares the workspace, assembles the team, writes the trace from start to end."""

from __future__ import annotations

import hashlib
import shutil
from collections.abc import Callable
from pathlib import Path

from teamlab.architectures import ARCHITECTURES, TeamContext
from teamlab.core.errors import StopRun
from teamlab.core.guards import LoopGuard
from teamlab.core.workbench import Workbench
from teamlab.experiments.plan import Experiment, RunSpec
from teamlab.harness import BudgetedLLMClient, TraceLogger, WorkspaceTools
from teamlab.llm.gateway import LLMGateway
from teamlab.llm.profiles import ModelProfile

ClientFactory = Callable[[TraceLogger], BudgetedLLMClient]


class ExperimentRunner:
    """Runs the specs of one experiment. Every run gets its own workspace, trace, client and team."""

    def __init__(self, experiment: Experiment, client_factory: ClientFactory | None = None) -> None:
        self._experiment = experiment
        self._profile = ModelProfile.load(experiment.profile)
        self._client_factory = client_factory  # tests inject a mock client here

    def run(self, spec: RunSpec) -> str:
        """Execute one run and return the reason why it ended."""
        workspace = self._prepare_workspace(spec)
        trace = self._open_trace(spec)
        team_class = ARCHITECTURES[spec.architecture]
        seed = self._experiment.seeds[spec.trial] if self._profile.supports_seed else None
        tools = WorkspaceTools(
            workspace, trace, self._experiment.tests_dir, mode=team_class.mode, owner_map=team_class.owner_map
        )
        trace.log_run_start(
            model_id=self._profile.model,
            temperature=self._profile.temperature,
            seed=seed,
            mode=team_class.mode,
            owner_map=team_class.owner_map,
            provider=self._profile.provider,
            reasoning_enabled=self._profile.reasoning_enabled,
        )
        self._log_settings(trace, spec)
        workbench = Workbench(tools, trace, "change" if spec.scenario == 2 else "base", LoopGuard())
        status, reason, detail = "error", "exception", ""
        try:
            change_spec = self._inject_change(trace, spec, workspace) if spec.scenario == 2 else None
            context = TeamContext(
                llm=LLMGateway(self._create_client(trace, spec, seed)),
                workbench=workbench,
                trace=trace,
                base_spec=self._experiment.base_spec.read_text(encoding="utf-8"),
                change_spec=change_spec,
            )
            team_class(context).run()
            status, reason = "ok", "finished"
        except StopRun as stop:
            status, reason, detail = "stopped", stop.reason, stop.detail
        finally:
            last_test = (
                workbench.last_test.headline if workbench.last_test else "no test since the last change"
            )
            trace.log_checkpoint("CP_final", {"files": fingerprint(workspace), "last_test": last_test})
            trace.log_run_end(status, f"{reason}: {detail}" if detail else reason)
        return reason

    # --- steps ----------------------------------------------------------------------------------------

    def _prepare_workspace(self, spec: RunSpec) -> Path:
        """Fresh and empty in scenario 1; an independent copy of the base result in scenario 2."""
        workspace = self._experiment.runs_dir / spec.run_id
        if workspace.exists():
            raise FileExistsError(f"{workspace} exists. Use --overwrite to replace this run.")
        if spec.scenario == 1:
            workspace.mkdir(parents=True)
        else:
            source = self._experiment.source_workspace(spec)
            shutil.copytree(source, workspace, ignore=shutil.ignore_patterns("__pycache__"))
        return workspace

    def _open_trace(self, spec: RunSpec) -> TraceLogger:
        log_path = self._experiment.logs_dir / f"{spec.run_id}.jsonl"
        log_path.unlink(missing_ok=True)
        return TraceLogger(log_path, spec.run_id, spec.scenario, spec.architecture, spec.trial)

    def _create_client(self, trace: TraceLogger, spec: RunSpec, seed: int | None) -> BudgetedLLMClient:
        if self._client_factory is not None:
            return self._client_factory(trace)
        limits = self._experiment.limits[spec.scenario]
        return self._profile.create_client(trace, seed, limits.max_calls, limits.max_total_tokens)

    def _log_settings(self, trace: TraceLogger, spec: RunSpec) -> None:
        """Settings that ``run_start`` has no field for."""
        limits = self._experiment.limits[spec.scenario]
        trace.log(
            "run_settings",
            payload={
                "experiment": self._experiment.name,
                "profile": self._profile.name,
                "max_output_tokens": self._profile.max_output_tokens,
                "max_input_tokens": self._profile.max_input_tokens,
                "context_window": self._profile.context_window,
                "max_calls": limits.max_calls,
                "max_total_tokens": limits.max_total_tokens,
            },
        )

    def _inject_change(self, trace: TraceLogger, spec: RunSpec, workspace: Path) -> str:
        """Record the state before the change, then hand out the change request."""
        source = self._experiment.source_workspace(spec)
        trace.log_checkpoint("CP_pre_change", {"files": fingerprint(workspace), "copied_from": source.name})
        trace.log_change_injected(self._experiment.change_spec.name)
        return self._experiment.change_spec.read_text(encoding="utf-8")


def fingerprint(workspace: Path) -> dict[str, str]:
    """Short SHA-256 of every file, so that a later manual edit of a workspace would be visible."""
    return {
        path.relative_to(workspace).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()[:16]
        for path in sorted(workspace.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts
    }
