"""Parser, gateway and experiment plan."""

from __future__ import annotations

import pytest

from helpers import act, write
from teamlab.core.actions import Finish, RunTests, WriteFile, parse_reply
from teamlab.core.errors import ProtocolError, StopRun
from teamlab.experiments.plan import EXPERIMENT_DIR, Experiment, RunSpec
from teamlab.harness import LLMAPIError, MockLLMClient, TraceLogger
from teamlab.llm.gateway import LLMGateway


def test_parser_reads_text_files_and_actions_in_order():
    reply = parse_reply("Plan first.\n" + write("a.py", "x = 1\n\ny = 2") + act("run_tests") + act("finish"))
    assert reply.text == "Plan first."
    assert reply.actions == (WriteFile("a.py", "x = 1\n\ny = 2\n"), RunTests(), Finish())


def test_parser_accepts_an_action_line_in_its_own_json_fence():
    write_part = '```json\n{"action": "write_file", "path": "a.py"}\n```\n```python\nx = 1\n```\n'
    raw = write_part + '```json\n{"action": "run_tests"}\n```'
    assert parse_reply(raw).actions == (WriteFile("a.py", "x = 1\n"), RunTests())
    assert parse_reply(raw).text == ""


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ('{"action": "write_file", "path": "a.py"}\nno block', "fenced block"),
        ('{"action": "write_file", "path": "a.py"}\n```python\nx = 1', "never closed"),
        ('{"action": "write_file"}\n```\nx\n```', "needs a"),
        ('{"action": "delete_everything"}', "Unknown action"),
        ('{"action": "run_tests"', "not valid JSON"),
    ],
)
def test_parser_explains_what_is_wrong(raw, message):
    with pytest.raises(ProtocolError, match=message):
        parse_reply(raw)


def gateway(tmp_path, replies) -> tuple[LLMGateway, list[float]]:
    waits: list[float] = []
    client = MockLLMClient(TraceLogger(tmp_path / "t.jsonl", "r", 1, "A", 1), replies)
    return LLMGateway(client, max_attempts=3, base_delay=1, sleep=waits.append), waits


def test_gateway_waits_and_retries(tmp_path):
    llm, waits = gateway(tmp_path, [LLMAPIError("busy"), LLMAPIError("busy", retry_after=7), "hello"])
    assert llm.chat([], "agent") == "hello"
    assert waits == [1, 7]


def test_gateway_stops_on_permanent_errors(tmp_path):
    llm, waits = gateway(tmp_path, [LLMAPIError("bad request", retryable=False)])
    with pytest.raises(StopRun, match="api_error"):
        llm.chat([], "agent")
    assert waits == []


def test_run_ids_are_parsed():
    spec = RunSpec.parse("s2_C-GUARD_t1")
    assert (spec.scenario, spec.architecture, spec.trial) == (2, "C-GUARD", 1)
    with pytest.raises(ValueError, match="Not a run id"):
        RunSpec.parse("s3_A_t1")


@pytest.mark.parametrize("path", sorted(EXPERIMENT_DIR.glob("*.yaml")), ids=lambda p: p.stem)
def test_experiment_files_are_complete(path):
    experiment = Experiment.load(path.stem)
    assert {spec.trial for spec in experiment.run_order} <= set(experiment.seeds)
    assert {spec.scenario for spec in experiment.run_order} <= set(experiment.limits)
    assert experiment.change_spec.is_file() and experiment.tests_dir.is_dir()


def test_change_runs_can_start_from_another_team():
    own = Experiment.load("contract-net")
    fair = Experiment.load("contract-net-from-c")
    run = RunSpec.parse("s2_D_t2")
    assert own.source_workspace(run) == own.runs_dir / "s1_D_t2"
    assert fair.source_workspace(run) == Experiment.load("main").runs_dir / "s1_C_t2"
