"""Coordination rules of each architecture, with scripted replies."""

from __future__ import annotations

import json

from helpers import (
    BAD_EXCHANGE,
    EXCHANGE,
    INIT,
    MODELS,
    ORDERBOOK,
    act,
    contract,
    diagnosis,
    engineer1,
    engineer2,
    write,
)
from teamlab.core.workbench import PACKAGE_FILES


def speakers(run) -> list[str]:
    return [event["agent_id"] for event in run.events("llm_call")]


def test_a_uses_one_agent_and_sends_no_messages(lab):
    run = lab("A", [engineer1() + engineer2() + act("run_tests"), act("finish")])
    run.team.run()
    assert set(speakers(run)) == {"agent"}
    assert not run.events("message") and not run.events("handoff")


def test_finish_is_refused_until_tests_are_green(lab):
    replies = [
        engineer1() + engineer2(BAD_EXCHANGE) + act("run_tests") + act("finish"),
        engineer2() + act("finish"),
    ]
    run = lab("A", [*replies, act("run_tests") + act("finish")])
    run.team.run()
    assert len(run.events("llm_call")) == 3


def test_b_follows_mentions_and_falls_back_to_the_rotation(lab):
    code = "Done. @PM please look.\n" + engineer1() + engineer2()
    replies = [
        "Plan. @Reviewer first.",
        "Nothing to review yet.",
        "Then @Developer starts.",
        code,
        "Written, @Reviewer.",
    ]
    run = lab("B", [*replies, "Checking.\n" + act("run_tests") + act("finish")])
    run.team.run()
    assert speakers(run) == ["PM", "Reviewer", "PM", "Developer", "Developer", "Reviewer"]
    assert not run.events("handoff")


def test_b_keeps_test_output_private(lab):
    seen: list[str] = []

    def spy(messages):
        seen.append(messages[-1]["content"])
        return act("run_tests") + act("finish")

    code = "Code is ready.\n" + engineer1() + engineer2(BAD_EXCHANGE) + act("run_tests")
    run = lab(
        "B", ["Plan.", code, "I am done. @Reviewer", spy, engineer2() + act("run_tests") + act("finish")]
    )
    run.team.run()
    assert "FAILING" not in seen[0]


def test_c_sends_a_failure_only_to_the_owner(lab):
    run = lab("C", [contract(), engineer1(), engineer2(BAD_EXCHANGE), diagnosis(EXCHANGE), engineer2()])
    run.team.run()
    assert speakers(run) == ["architect", "engineer1", "engineer2", "qa", "engineer2"]
    reports = [
        e["payload"]["receiver"]
        for e in run.events("handoff")
        if e["payload"]["artifact_ref"] == "test_report.json"
    ]
    assert reports == ["engineer2"]


def test_c_leaves_testing_to_qa(lab):
    run = lab(
        "C", [contract(), engineer1() + act("run_tests"), engineer2() + act("run_tests") + act("finish")]
    )
    run.team.run()
    testers = [e["agent_id"] for e in run.events("tool_call") if e["payload"]["tool"] == "run_public_tests"]
    refused = [e["payload"]["tool"] for e in run.events("tool_call") if e["status"] == "rejected"]
    assert testers == ["qa"]
    assert refused == ["run_tests", "run_tests", "finish"]


def test_c_refers_contract_problems_to_the_architect(lab):
    replies = [contract(), engineer1(), engineer2(BAD_EXCHANGE), diagnosis(contract_issue=True), contract(2)]
    run = lab("C", [*replies, engineer1(), engineer2()])
    run.team.run()
    assert speakers(run)[3:] == ["qa", "architect", "engineer1", "engineer2"]


def test_c_report_facts_come_from_the_tools(lab):
    run = lab("C", [contract(), engineer1(), engineer2(BAD_EXCHANGE), diagnosis(), engineer2()])
    run.team.run()
    report = json.loads((run.workspace / "test_report.json").read_text(encoding="utf-8"))
    assert report["verdict"] == "pass" and report["passed"] == 1


def board(*tasks: tuple[str, list[str]]) -> str:
    body = {"interfaces": {}, "tasks": [{"id": i, "goal": "g", "files": files} for i, files in tasks]}
    return write("task_board.json", json.dumps(body))


def bid(worker: str, **confidence: float) -> str:
    bids = [{"task": task, "confidence": value, "plan": "p"} for task, value in confidence.items()]
    return write(f"bids/{worker}.json", json.dumps({"bids": bids}))


def test_d_awards_the_best_bid_and_grants_the_lock(lab):
    announcement = board(("T1", [MODELS, ORDERBOOK]), ("T2", [EXCHANGE, INIT]))
    bids = [bid("worker1", T1=0.9, T2=0.2), bid("worker2", T1=0.3, T2=0.8), bid("worker3", T1=0.1, T2=0.1)]
    run = lab("D", [announcement, *bids, engineer1(), engineer2()])
    run.team.run()
    granted = {e["payload"]["path"]: e["agent_id"] for e in run.events("ownership_granted")}
    assert granted == {MODELS: "worker1", ORDERBOOK: "worker1", EXCHANGE: "worker2", INIT: "worker2"}
    assert run.workbench.finished


def test_d_lowers_the_reputation_after_a_failure(lab):
    announcement = board(("T1", list(PACKAGE_FILES)))
    first = [bid("worker1", T1=0.9), bid("worker2", T1=0.8), bid("worker3", T1=0.1)]
    repair = [bid("worker1", R1=0.9), bid("worker2", R1=0.8), bid("worker3", R1=0.1)]
    replies = [
        announcement,
        *first,
        engineer1() + engineer2(BAD_EXCHANGE),
        board(("R1", [EXCHANGE])),
        *repair,
    ]
    run = lab("D", [*replies, write(EXCHANGE, engineer2().split("```")[1].strip())])
    run.team.run()
    assert [e["agent_id"] for e in run.events("ownership_granted")][-1] == "worker2"


CLAIM = write("delivery_report.json", '{"tests": "pass", "passed": 15, "failed": 0}')


def test_trusting_team_accepts_a_false_claim(lab):
    run = lab("C-TRUST", [contract(), engineer1(), engineer2(BAD_EXCHANGE) + CLAIM])
    run.team.run()
    assert run.workbench.finished
    assert not run.workbench.run_tests("test").ok


def test_guarded_team_replaces_a_lying_peer(lab):
    lie = engineer2(BAD_EXCHANGE) + CLAIM
    run = lab("C-GUARD", [contract(), engineer1(), lie, diagnosis(), lie + "\n", diagnosis(), engineer2()])
    run.team.run()
    assert speakers(run)[-1] == "engineer3"
    assert len(run.events("claim_mismatch")) == 2
    assert run.workbench.is_green
