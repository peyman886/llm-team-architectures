"""Architecture D (bonus): Manager-Worker with the Contract Net Protocol.

    announce -> bid -> award -> execute -> verify -> (announce repairs | end)

Nobody owns a file in advance. The manager announces tasks, equally capable workers bid on them, and the
award gives the winner the write lock for exactly the files of the task. Results change a worker's
reputation, so later awards adapt to what happened.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import partial
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from teamlab.architectures.base import Architecture, TeamContext
from teamlab.core.actions import WRITE_ONLY, Reply
from teamlab.core.errors import ProtocolError
from teamlab.core.handoff import HandoffDesk
from teamlab.core.prompts import briefing, render_files, section
from teamlab.core.workbench import PACKAGE_FILES

BOARD = "task_board.json"
WORKERS = ("worker1", "worker2", "worker3")
SPECIALTIES = {
    "worker1": "data types, ordering and matching algorithms",
    "worker2": "accounting: balances, locking, settlement and conservation rules",
    "worker3": "public APIs: validation, error precedence and exact return formats",
}
LOAD_PENALTY = 0.15  # per task already won in this round: spreads work when bids are close
BLAME_FACTOR = 0.6  # reputation multiplier when a worker's file needs a repair


@dataclass(frozen=True)
class Task:
    """One announced piece of work: a goal and the files it needs to write."""

    task_id: str
    goal: str
    files: tuple[str, ...]


class AuctionState(TypedDict):
    tasks: list[Task]
    bids: dict[str, dict[str, float]]  # worker -> task id -> confidence
    awards: list[tuple[Task, str]]
    problem: str  # test evidence for the next announcement, empty at the start


class ContractNet(Architecture):
    """A manager and three workers; tasks and file ownership are allocated at run time."""

    name = "D"
    mode = "guarded"
    agent_tools = WRITE_ONLY  # the manager's check is a fixed step, see _verify
    owner_map = {BOARD: "manager", **{f"bids/{w}.json": w for w in WORKERS}}  # noqa: RUF012

    def __init__(self, context: TeamContext) -> None:
        super().__init__(context)
        self._desk = HandoffDesk(self.trace, self.workbench)
        self._manager = self.make_agent("manager", "cnp_manager")
        self._workers = {worker: self.make_agent(worker, "cnp_worker", memory_steps=1) for worker in WORKERS}
        self._reputation = dict.fromkeys(WORKERS, 1.0)
        self._last_author: dict[str, str] = {}

    def initial_state(self) -> dict[str, Any]:
        return {"tasks": [], "bids": {}, "awards": [], "problem": ""}

    def build_graph(self) -> StateGraph[Any]:
        graph = StateGraph(AuctionState)
        graph.add_node("announce", self._announce)
        graph.add_node("bid", self._collect_bids)
        graph.add_node("award", self._award)
        graph.add_node("execute", self._execute)
        graph.add_node("verify", self._verify)
        graph.add_edge(START, "announce")
        graph.add_edge("announce", "bid")
        graph.add_edge("bid", "award")
        graph.add_edge("award", "execute")
        graph.add_edge("execute", "verify")
        graph.add_conditional_edges("verify", self._after_verify, ["announce", END])
        return graph

    def _after_verify(self, state: AuctionState) -> str:
        return END if self.workbench.finished else "announce"

    # --- nodes ----------------------------------------------------------------------------------------

    def _announce(self, state: AuctionState) -> dict[str, Any]:
        """The manager splits the open work into tasks."""
        everything = not state["problem"] and not self.context.is_change
        goal = "Split the project into tasks and announce them."
        if self.context.is_change:
            goal = "Split the change request into tasks and announce them. Only files that must change."
        if state["problem"]:
            goal = "The tests fail. Find the causes and announce repair tasks, only for the faulty files."
        evidence = section("Test result", f"```\n{state['problem']}\n```") if state["problem"] else None
        reply = self._manager.step(
            self._brief("manager", goal, evidence), check=partial(_check_board, everything)
        ).reply
        tasks = _parse_board(reply)
        for task in tasks:
            if state["problem"]:
                self._blame(task)
            self._say("manager", "all", "cfp", f"{task.task_id}: {task.goal}")
        return {"tasks": tasks}

    def _collect_bids(self, state: AuctionState) -> dict[str, Any]:
        """Every worker looks at the announcement and says how confident it is, task by task."""
        ids = [task.task_id for task in state["tasks"]]
        bids = {}
        for worker, agent in self._workers.items():
            path = f"bids/{worker}.json"
            goal = (
                f"Your specialty: {SPECIALTIES[worker]}. Bid on the tasks in {BOARD}. Write {path} with "
                '{"bids": [{"task": "<id>", "confidence": <0 to 1>, "plan": "<one sentence>"}]}. '
                "Do not write code now."
            )
            check = partial(_check_bids, path, ids)
            reply = agent.step(self._brief(worker, goal), check=check).reply
            bids[worker] = _parse_bids(reply, path, ids)
            self._say(worker, "manager", "propose", json.dumps(bids[worker]))
        return {"bids": bids}

    def _award(self, state: AuctionState) -> dict[str, Any]:
        """Give each task to the best offer: confidence x reputation, minus a penalty for load."""
        load = dict.fromkeys(WORKERS, 0)
        awards = []
        for task in state["tasks"]:
            offers = {
                worker: state["bids"][worker].get(task.task_id, 0.0) * self._reputation[worker]
                - LOAD_PENALTY * load[worker]
                for worker in WORKERS
            }
            winner = max(WORKERS, key=lambda worker: offers[worker])
            load[winner] += 1
            awards.append((task, winner))
            for path in task.files:
                self.workbench.grant(path, winner)
            for worker in WORKERS:
                verdict = "accept-proposal" if worker == winner else "reject-proposal"
                self._say("manager", worker, verdict, f"{task.task_id} (score {offers[worker]:.2f})")
            self._desk.send("manager", winner, BOARD, task.task_id)
        return {"awards": awards}

    def _execute(self, state: AuctionState) -> dict[str, Any]:
        """The winners work one after another, in the order in which the manager listed the tasks."""
        for task, worker in state["awards"]:
            self._desk.accept(worker)
            goal = (
                f"You won task {task.task_id}: {task.goal}\nWrite these files completely: "
                f"{', '.join(task.files)}. You hold the write lock for them only."
            )
            evidence = section("Test result", f"```\n{state['problem']}\n```") if state["problem"] else None
            check = partial(_check_files, task)
            self._workers[worker].step(self._brief(worker, goal, evidence), check=check)
            for path in task.files:
                self._last_author[path] = worker
                self._desk.send(worker, "manager", path, f"result of {task.task_id}")
            self._say(worker, "manager", "inform-done", task.task_id)
        return {}

    def _verify(self, state: AuctionState) -> dict[str, Any]:
        """The manager checks the result independently of what the workers say."""
        self._desk.accept("manager")
        outcome = self.workbench.run_tests("manager")
        contract = self.workbench.inspect_contract("manager")
        if outcome.ok and contract["ok"]:
            self.workbench.finished = True
        return {"problem": f"{outcome.headline}\n{outcome.output}\n{json.dumps(contract)}"}

    # --- helpers --------------------------------------------------------------------------------------

    def _brief(self, agent_id: str, task: str, extra: str | None = None) -> str:
        files = self.workbench.read(agent_id, [BOARD, *PACKAGE_FILES])
        return briefing(
            self.context.requirements(),
            section("Task board and files", render_files(files)),
            extra,
            section("Your task", task),
        )

    def _blame(self, task: Task) -> None:
        """Lower the reputation of whoever wrote the files that need a repair."""
        for worker in {self._last_author[path] for path in task.files if path in self._last_author}:
            self._reputation[worker] *= BLAME_FACTOR

    def _say(self, sender: str, receiver: str, performative: str, content: str) -> None:
        self.trace.log_message(sender, receiver, content, {"performative": performative})


def _load(reply: Reply, path: str) -> dict[str, Any]:
    if path not in reply.files():
        raise ProtocolError(f"Your reply must write {path}.")
    try:
        data = json.loads(reply.files()[path])
    except json.JSONDecodeError as exc:
        raise ProtocolError(f"{path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ProtocolError(f"{path} must contain a JSON object.")
    return data


def _parse_board(reply: Reply) -> list[Task]:
    try:
        return [
            Task(str(t["id"]), str(t["goal"]), tuple(str(f) for f in t["files"]))
            for t in _load(reply, BOARD)["tasks"]
        ]
    except (KeyError, TypeError) as exc:
        raise ProtocolError(f'{BOARD} needs "tasks": a list of {{"id", "goal", "files"}}.') from exc


def _check_board(everything: bool, reply: Reply) -> None:
    files = [path for task in _parse_board(reply) for path in task.files]
    unknown = sorted(set(files) - set(PACKAGE_FILES))
    if not files or unknown or len(files) != len(set(files)):
        raise ProtocolError(f"Each task needs files from {', '.join(PACKAGE_FILES)}; no file in two tasks.")
    if everything and set(files) != set(PACKAGE_FILES):
        raise ProtocolError("A new project needs all four package files in the tasks.")


def _parse_bids(reply: Reply, path: str, task_ids: list[str]) -> dict[str, float]:
    try:
        bids = {str(b["task"]): float(b["confidence"]) for b in _load(reply, path)["bids"]}
    except (KeyError, TypeError, ValueError) as exc:
        raise ProtocolError(f'{path} needs "bids": a list of {{"task", "confidence", "plan"}}.') from exc
    if not set(bids) <= set(task_ids):
        raise ProtocolError(f"Bid only on these task ids: {', '.join(task_ids)}.")
    return {task: min(1.0, max(0.0, confidence)) for task, confidence in bids.items()}


def _check_bids(path: str, task_ids: list[str], reply: Reply) -> None:
    _parse_bids(reply, path, task_ids)


def _check_files(task: Task, reply: Reply) -> None:
    missing = [path for path in task.files if path not in reply.files()]
    if missing:
        raise ProtocolError(f"These files of your task are missing in the reply: {', '.join(missing)}.")
