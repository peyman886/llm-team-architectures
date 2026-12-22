"""Architecture B: PM, Developer and Reviewer talk on a shared free-text board.

There is no contract, no formal handoff and no file lock. The only thing that travels between the agents is
prose; a teammate's test output is private unless the teammate writes about it.
"""

from __future__ import annotations

import operator
import re
from dataclasses import dataclass
from typing import Annotated, Any, TypedDict

from langgraph.graph import END, START, StateGraph

from teamlab.architectures.base import Architecture, TeamContext
from teamlab.core.prompts import briefing, render_files, section

ROTATION = {"PM": "Developer", "Developer": "Reviewer", "Reviewer": "PM"}
ROLE_PROMPTS = {"PM": "team_pm", "Developer": "team_developer", "Reviewer": "team_reviewer"}
STEPS_PER_TURN = 3  # an agent may act, look at the result and act again before the floor passes on
BOARD_WINDOW = 12
MEMORY_STEPS = 2
MENTION = re.compile(r"@(PM|Developer|Reviewer)\b")


@dataclass(frozen=True)
class Post:
    sender: str
    text: str


class BoardState(TypedDict):
    board: Annotated[list[Post], operator.add]
    speaker: str


class FreeTextTeam(Architecture):
    """Three roles, one message board, everybody may edit everything."""

    name = "B"

    def __init__(self, context: TeamContext) -> None:
        super().__init__(context)
        self._agents = {
            role: self.make_agent(role, prompt, memory_steps=MEMORY_STEPS)
            for role, prompt in ROLE_PROMPTS.items()
        }

    def initial_state(self) -> dict[str, Any]:
        opening = "New project: build `mini_exchange` as specified."
        if self.context.is_change:
            opening = "The customer sent a change request for our existing package. Please implement it."
        self.trace.log_message("orchestrator", "all", opening)
        return {"board": [Post("Customer", opening)], "speaker": "PM"}

    def build_graph(self) -> StateGraph[Any]:
        graph = StateGraph(BoardState)
        for role in self._agents:
            graph.add_node(role, self._turn)
            graph.add_conditional_edges(role, self._route, [*self._agents, END])
        graph.add_edge(START, "PM")
        return graph

    def _route(self, state: BoardState) -> str:
        return END if self.workbench.finished else state["speaker"]

    def _turn(self, state: BoardState) -> dict[str, Any]:
        role = state["speaker"]
        posts: list[Post] = []
        for _ in range(STEPS_PER_TURN):
            step = self._agents[role].step(self._brief(role, state["board"] + posts))
            if step.reply.text:
                posts.append(Post(role, step.reply.text))
                self.trace.log_message(role, "all", step.reply.text)
            if not step.reply.actions or self.workbench.finished:
                break
        return {"board": posts, "speaker": self._next_speaker(role, posts)}

    def _brief(self, role: str, board: list[Post]) -> str:
        messages = "\n\n".join(f"**{post.sender}:** {post.text}" for post in board[-BOARD_WINDOW:])
        return briefing(
            self.context.requirements(),
            section("Current files", render_files(self.workbench.read(role))),
            section("Message board", messages),
            section("Your turn", f"You are the {role}. Write to the board and act if needed."),
        )

    @staticmethod
    def _next_speaker(role: str, posts: list[Post]) -> str:
        """The teammate mentioned last in this turn gets the floor; otherwise the fixed rotation applies."""
        mentions = [name for post in posts for name in MENTION.findall(post.text) if name != role]
        return mentions[-1] if mentions else ROTATION[role]
