"""Architecture C: a standard operating procedure in the style of MetaGPT.

    Architect -> Engineer 1 -> Engineer 2 -> QA -> (owner of the faulty file | Architect) -> QA -> ...

Agents never chat. They exchange versioned artifacts (``design_contract.json``, code files and
``test_report.json``) through formal handoffs, and the toolkit rejects writes outside an agent's files.
"""

from __future__ import annotations

import json
from functools import partial
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from teamlab.architectures.artifacts import (
    CONTRACT,
    REPORT,
    check_contract,
    check_diagnosis,
    merge_report,
    suspect_from_traceback,
)
from teamlab.architectures.base import Architecture, TeamContext
from teamlab.core.actions import WRITE_ONLY, Reply, WriteFile
from teamlab.core.errors import ProtocolError
from teamlab.core.handoff import HandoffDesk
from teamlab.core.prompts import briefing, render_files, section
from teamlab.core.workbench import PACKAGE_FILES, TestOutcome

MODELS, ORDERBOOK, EXCHANGE, INIT = PACKAGE_FILES


class PipelineState(TypedDict):
    queue: list[str]  # agents that still have to work before the next QA pass
    stage: str  # "build" (implement the contract) or "fix" (repair what QA reported)


class SopPipeline(Architecture):
    """Architect, two engineers with separate modules, and QA."""

    name = "C"
    mode = "guarded"
    agent_tools = WRITE_ONLY  # testing is QA's step of the procedure, see _verify
    owner_map = {  # noqa: RUF012  (declared as ClassVar in the base class)
        CONTRACT: "architect",
        MODELS: "engineer1",
        ORDERBOOK: "engineer1",
        EXCHANGE: "engineer2",
        INIT: "engineer2",
        REPORT: "qa",
    }
    readable = {  # noqa: RUF012  own files plus the modules they import
        "architect": (CONTRACT, REPORT),
        "engineer1": (CONTRACT, REPORT, MODELS, ORDERBOOK),
        "engineer2": (CONTRACT, REPORT, *PACKAGE_FILES),
        "qa": (CONTRACT, *PACKAGE_FILES),
    }

    def __init__(self, context: TeamContext) -> None:
        super().__init__(context)
        self.desk = HandoffDesk(self.trace, self.workbench)
        self.owners = dict(self.owner_map)  # current owners; a subclass may reassign files during a run
        self._architect = self.make_agent("architect", "sop_architect")
        self._engineers = {
            "engineer1": self.make_agent("engineer1", "sop_engineer1", memory_steps=1),
            "engineer2": self.make_agent("engineer2", "sop_engineer2", memory_steps=1),
        }
        self._qa = self.make_agent("qa", "sop_qa")

    def initial_state(self) -> dict[str, Any]:
        return {"queue": ["architect"], "stage": "build"}

    def build_graph(self) -> StateGraph[Any]:
        graph = StateGraph(PipelineState)
        graph.add_node("architect", self._design)
        for engineer in self._engineers:
            graph.add_node(engineer, partial(self._implement, engineer))
        graph.add_node("qa", self._verify)
        graph.add_edge(START, "architect")
        for worker in ("architect", *self._engineers):
            graph.add_conditional_edges(worker, self._next_worker, [*self._engineers, "qa"])
        graph.add_conditional_edges("qa", self._after_qa, ["architect", *self._engineers, END])
        return graph

    # --- routing --------------------------------------------------------------------------------------

    @staticmethod
    def _next_worker(state: PipelineState) -> str:
        return state["queue"][0] if state["queue"] else "qa"

    def _after_qa(self, state: PipelineState) -> str:
        return END if self.workbench.finished else state["queue"][0]

    # --- nodes ----------------------------------------------------------------------------------------

    def _design(self, state: PipelineState) -> dict[str, Any]:
        """Turn the specification (or a reported contract problem) into the next contract version."""
        self.desk.accept("architect")
        task = "Write design_contract.json for the package."
        if self.context.is_change:
            task = "Update design_contract.json for the change request. Name every module that must change."
        if state["stage"] == "fix":
            task = "QA reported a contract problem (see test_report.json). Correct design_contract.json."
        self._architect.step(self._brief("architect", task), check=check_contract)
        engineers = sorted({self.owners[path] for path in PACKAGE_FILES})
        for engineer in engineers:
            self.desk.send("architect", engineer, CONTRACT, "implement this contract version")
        return {"queue": engineers, "stage": "build"}

    def _implement(self, engineer: str, state: PipelineState) -> dict[str, Any]:
        """Write the owned files: all of them in the build stage, the faulty ones in the fix stage."""
        self.desk.accept(engineer)
        owned = [path for path in PACKAGE_FILES if self.owners[path] == engineer]
        building = state["stage"] == "build"
        if building and not self.context.is_change:
            task = f"Implement the contract. Write all your files: {', '.join(owned)}."
        elif building:
            task = (
                f"Bring your files to the new contract version: {', '.join(owned)}. Rewrite what must change."
            )
        else:
            task = "QA found failures in your files (see test_report.json). Fix the cause."
        required = owned if building and not self.context.is_change else []
        check = partial(check_delivery, required)
        self._engineers[engineer].step(self._brief(engineer, task), check=check)
        queue = state["queue"][1:]
        receiver = queue[0] if queue else "qa"
        for path in owned:
            self.desk.send(engineer, receiver, path, "ready for the next step")
        return {"queue": queue}

    def _verify(self, state: PipelineState) -> dict[str, Any]:
        """Run the checks, write the report and send it to the owner of the faulty file only."""
        self.desk.accept("qa")
        outcome = self.workbench.run_tests("qa")
        contract = self.workbench.inspect_contract("qa")
        if outcome.ok and contract["ok"]:
            self._write_report(merge_report(outcome, contract, diagnosis={}))
            self.workbench.finished = True
            return {"queue": []}
        return self._report_failure(outcome, contract)

    def _report_failure(self, outcome: TestOutcome, contract: dict[str, Any]) -> dict[str, Any]:
        diagnosis = self._diagnose(outcome, contract)
        self._write_report(merge_report(outcome, contract, diagnosis))
        targets = self._owners_at_fault(diagnosis, outcome)
        for target in targets:
            self.desk.send("qa", target, REPORT, diagnosis.get("summary", ""))
        return {"queue": targets, "stage": "fix"}

    # --- helpers --------------------------------------------------------------------------------------

    def _brief(self, agent_id: str, task: str, extra: str | None = None) -> str:
        files = self.workbench.read(agent_id, self.readable[agent_id])
        return briefing(
            self.context.requirements(),
            section("Artifacts and files", render_files(files)),
            extra,
            section("Your task", task),
        )

    def _diagnose(self, outcome: TestOutcome, contract: dict[str, Any]) -> dict[str, Any]:
        evidence = section(
            "Results of run_tests and inspect_contract",
            f"{outcome.headline}\n```\n{outcome.output}\n```\n{json.dumps(contract)}",
        )
        task = "The checks failed. Find the cause of each failure and write test_report.json."
        reply = self._qa.decide(self._brief("qa", task, evidence), check=check_diagnosis)
        return dict(json.loads(reply.files()[REPORT]))

    def _write_report(self, report: dict[str, Any]) -> None:
        self.workbench.write("qa", REPORT, json.dumps(report, indent=2, ensure_ascii=False) + "\n")

    def _owners_at_fault(self, diagnosis: dict[str, Any], outcome: TestOutcome) -> list[str]:
        """Owners of the suspected files; the traceback decides when the diagnosis names none."""
        if diagnosis["contract_issue"]:
            return ["architect"]
        suspects = [failure["suspect_file"] for failure in diagnosis["failures"]]
        owners = {self.owners[path] for path in suspects if path in PACKAGE_FILES}
        if not owners:
            owners = {self.owners[suspect_from_traceback(outcome.output, default=EXCHANGE)]}
        return sorted(owners)


def check_delivery(required: list[str], reply: Reply) -> None:
    written = reply.files()
    if not any(isinstance(action, WriteFile) for action in reply.actions):
        raise ProtocolError("You must deliver code: use write_file for at least one of your files.")
    missing = [path for path in required if path not in written]
    if missing:
        raise ProtocolError(f"These files of yours are missing in the reply: {', '.join(missing)}.")
