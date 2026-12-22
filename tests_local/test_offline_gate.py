"""The four offline engineering checks of the assignment (section 8). No model, no network."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from helpers import (
    BAD_EXCHANGE,
    EXCHANGE,
    act,
    contract,
    diagnosis,
    engineer1,
    engineer2,
    write,
)
from teamlab.core.actions import WriteFile
from teamlab.core.errors import StopRun
from teamlab.experiments.plan import Experiment, Limits, RunSpec
from teamlab.experiments.runner import ExperimentRunner
from teamlab.harness import BASE_SPEC, CHANGE_SPEC, MockLLMClient

REQUIRED_EVENTS_S2 = {
    "run_start",
    "llm_call",
    "tool_call",
    "handoff",
    "handoff_ack",
    "checkpoint",
    "change_injected",
    "run_end",
}


# --- Gate 1: recovery from broken JSON, bounded retries -----------------------------------------------


def test_gate1_recovers_from_broken_json(lab):
    run = lab(
        "A",
        [
            '{"action": "run_tests"',
            "no action at all",
            engineer1() + engineer2() + act("run_tests"),
            act("finish"),
        ],
    )
    run.team.run()
    assert run.workbench.finished
    assert len(run.events("format_error")) == 2
    assert len(run.events("llm_call")) == 4


def test_gate1_gives_up_after_bounded_retries(lab):
    run = lab("A", ['{"action": broken}'])  # the mock repeats its last reply forever
    with pytest.raises(StopRun) as stop:
        run.team.run()
    assert stop.value.reason == "unusable_replies"
    assert len(run.events("llm_call")) == 3


def test_gate1_invalid_contract_json_is_retried(lab):
    broken = write("design_contract.json", '{"modules": ')
    run = lab("C", [broken, contract(), engineer1(), engineer2()])
    run.team.run()
    assert "not valid JSON" in run.events("format_error")[0]["payload"]["error"]
    assert run.workbench.finished


# --- Gate 2: repetitive loops and optional caps end cleanly ------------------------------------------


def test_gate2_stops_identical_writes(lab):
    run = lab("A", [write(EXCHANGE, "x = 1")])
    with pytest.raises(StopRun) as stop:
        run.team.run()
    assert stop.value.reason == "repetitive_loop"
    assert len(run.events("llm_call")) == 3


def test_gate2_stops_at_the_call_cap(lab):
    run = lab("B", ["Let us talk. @Developer"], max_calls=5)
    with pytest.raises(StopRun) as stop:
        run.team.run()
    assert stop.value.reason == "budget_exhausted"
    assert len(run.events("llm_call")) == 5


def test_gate2_stops_at_the_token_cap(lab):
    run = lab("A", [write(EXCHANGE, "x = 1")], max_total_tokens=3000, max_output_tokens=2048)
    with pytest.raises(StopRun) as stop:
        run.team.run()
    assert stop.value.reason == "budget_exhausted"


# --- Gate 3: guarded mode ----------------------------------------------------------------------------


def test_gate3_rejects_and_logs_foreign_writes(lab):
    run = lab("C", [])
    [observation] = run.workbench.execute("engineer1", [WriteFile(EXCHANGE, "stolen = True")])
    assert "NOT_OWNER" in observation
    [event] = run.events("ownership_rejected")
    assert event["agent_id"] == "engineer1"
    assert event["payload"]["allowed_owners"] == ["engineer2"]
    assert not (run.workspace / EXCHANGE).exists()


def test_gate3_lets_owners_write(lab):
    run = lab("C", [])
    [observation] = run.workbench.execute("engineer2", [WriteFile(EXCHANGE, "mine = True")])
    assert "saved as version 1" in observation


def test_gate3_permissive_mode_logs_overwrites(lab):
    run = lab("B", [])
    run.workbench.execute("Developer", [WriteFile(EXCHANGE, "a = 1")])
    run.workbench.execute("Reviewer", [WriteFile(EXCHANGE, "a = 2")])
    [event] = run.events("file_overwrite")
    assert event["payload"]["previous_writer"] == "Developer"


# --- Gate 4: valid trace, no access outside the workspace --------------------------------------------


@pytest.mark.parametrize(
    "path", ["../outside.py", "/etc/outside.py", "C:\\outside.py", "mini_exchange/../../x.py"]
)
def test_gate4_blocks_paths_outside_the_workspace(lab, path):
    run = lab("A", [])
    [observation] = run.workbench.execute("agent", [WriteFile(path, "x = 1")])
    assert "REJECTED" in observation
    assert run.events("tool_call")[-1]["status"] == "rejected"
    assert not list(run.workspace.parent.glob("*.py"))


def test_gate4_trace_is_valid_for_the_course_evaluator(tmp_path: Path, monkeypatch):
    """Two full mock runs of C (base with one repair, then the change) checked with ``evaluate.py``."""
    from evaluate import _analyze_trace

    base = [contract(), engineer1(), engineer2(BAD_EXCHANGE), diagnosis(), engineer2()]
    change = [contract(2), engineer1() + "\n", engineer2(BAD_EXCHANGE), diagnosis(), engineer2()]
    experiment = _mock_experiment(tmp_path)
    for run_id, replies in (("s1_C_t1", base), ("s2_C_t1", change)):
        runner = ExperimentRunner(experiment, client_factory=lambda trace, r=replies: MockLLMClient(trace, r))
        assert runner.run(RunSpec.parse(run_id)) == "finished"
        scenario = int(run_id[1])
        result = _analyze_trace(experiment.logs_dir / f"{run_id}.jsonl", scenario, "C")
        assert result["trace_valid"] is True
        assert result["handoff_validity"] == 1.0
    lines = (experiment.logs_dir / "s2_C_t1.jsonl").read_text(encoding="utf-8").splitlines()
    assert {json.loads(line)["event_type"] for line in lines} >= REQUIRED_EVENTS_S2


def test_gate4_change_run_leaves_the_base_workspace_untouched(tmp_path: Path):
    from teamlab.experiments.runner import fingerprint

    experiment = _mock_experiment(tmp_path)
    replies = {
        "s1_C_t1": [contract(), engineer1(), engineer2()],
        "s2_C_t1": [contract(2), engineer1(), engineer2()],
    }
    before = None
    for run_id, script in replies.items():
        runner = ExperimentRunner(experiment, client_factory=lambda trace, r=script: MockLLMClient(trace, r))
        runner.run(RunSpec.parse(run_id))
        before = before or fingerprint(experiment.runs_dir / "s1_C_t1")
    assert fingerprint(experiment.runs_dir / "s1_C_t1") == before
    assert fingerprint(experiment.runs_dir / "s2_C_t1") != before


def _mock_experiment(folder: Path) -> Experiment:
    from conftest import stub_tests

    return Experiment(
        name="mock",
        title="offline gate",
        profile="qwen4-local",
        output_dir=folder,
        source_dir=folder / "runs",
        base_spec=BASE_SPEC,
        change_spec=CHANGE_SPEC,
        tests_dir=stub_tests(folder),
        seeds={1: 1},
        limits={1: Limits(), 2: Limits()},
        run_order=(),
    )
