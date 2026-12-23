"""What all team architectures have in common.

``Architecture`` is a template method: ``run`` is the same for everybody, a subclass only describes its
team as a LangGraph graph. The controlled variables of the experiment (model, tools, specification, action
format, definition of done) live in ``TeamContext`` and are therefore equal by construction.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from langgraph.errors import GraphRecursionError
from langgraph.graph import StateGraph

from teamlab.core.actions import ALL_TOOLS
from teamlab.core.agent import Agent
from teamlab.core.errors import StopRun
from teamlab.core.prompts import briefing, section, system_prompt
from teamlab.core.workbench import Workbench
from teamlab.harness import TraceLogger
from teamlab.llm.gateway import ChatModel

MAX_GRAPH_STEPS = 200  # safety net; the call and token caps end a run much earlier


@dataclass(frozen=True)
class TeamContext:
    """Everything a team receives from the outside."""

    llm: ChatModel
    workbench: Workbench
    trace: TraceLogger
    base_spec: str
    change_spec: str | None = None  # set in the change scenario only

    @property
    def is_change(self) -> bool:
        return self.change_spec is not None

    def requirements(self) -> str:
        """The specification text every agent of every architecture receives, word for word."""
        change = (
            section("Change request (implement this now)", self.change_spec) if self.change_spec else None
        )
        return briefing(section("Specification", self.base_spec), change)


class Architecture(ABC):
    """A way to organise a team. Subclasses define ``name``, the rules (owners, tools) and the graph."""

    name: ClassVar[str]
    mode: ClassVar[str] = "permissive"
    owner_map: ClassVar[dict[str, str]] = {}
    agent_tools: ClassVar[frozenset[str]] = ALL_TOOLS  # what the agents may do themselves

    def __init__(self, context: TeamContext) -> None:
        self.context = context
        self.workbench = context.workbench
        self.trace = context.trace

    @abstractmethod
    def build_graph(self) -> StateGraph[Any]:
        """Nodes are agents (or their steps), edges are the coordination protocol."""

    @abstractmethod
    def initial_state(self) -> dict[str, Any]: ...

    def run(self) -> None:
        """Work until the graph ends. Raises ``StopRun`` when a guard ends the run first."""
        graph = self.build_graph().compile()
        try:
            graph.invoke(self.initial_state(), {"recursion_limit": MAX_GRAPH_STEPS})
        except GraphRecursionError as exc:
            raise StopRun("graph_step_limit", str(exc)) from exc

    def make_agent(self, agent_id: str, role: str, memory_steps: int = 0) -> Agent:
        return Agent(
            agent_id,
            system_prompt(role),
            self.context.llm,
            self.workbench,
            self.trace,
            memory_steps=memory_steps,
            tools=self.agent_tools,
        )
