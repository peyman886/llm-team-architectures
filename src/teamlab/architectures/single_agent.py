"""Architecture A: one agent in a ReAct loop (reason, act, observe, repeat)."""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from teamlab.architectures.base import Architecture, TeamContext
from teamlab.core.actions import Reply
from teamlab.core.errors import ProtocolError
from teamlab.core.prompts import briefing, render_files, section

MEMORY_STEPS = 4


class LoopState(TypedDict):
    reply: Reply | None


class SingleAgent(Architecture):
    """The baseline: no roles, no messages, no handoffs."""

    name = "A"

    def __init__(self, context: TeamContext) -> None:
        super().__init__(context)
        self._agent = self.make_agent("agent", "single_agent", memory_steps=MEMORY_STEPS)

    def initial_state(self) -> dict[str, Any]:
        return {"reply": None}

    def build_graph(self) -> StateGraph[Any]:
        graph = StateGraph(LoopState)
        graph.add_node("reason", self._reason)
        graph.add_node("act", self._act)
        graph.add_edge(START, "reason")
        graph.add_edge("reason", "act")
        graph.add_conditional_edges("act", self._after_act, ["reason", END])
        return graph

    def _reason(self, state: LoopState) -> dict[str, Any]:
        brief = briefing(
            self.context.requirements(),
            section("Current files", render_files(self.workbench.read("agent"))),
            section("Your task", "Decide the next step and take it."),
        )
        return {"reply": self._agent.decide(brief, check=_must_act)}

    def _act(self, state: LoopState) -> dict[str, Any]:
        assert state["reply"] is not None
        self._agent.act(state["reply"])
        return {}

    def _after_act(self, state: LoopState) -> str:
        return END if self.workbench.finished else "reason"


def _must_act(reply: Reply) -> None:
    if not reply.actions:
        raise ProtocolError("You work alone, so a message without an action has no effect. Add an action.")
