"""An agent: a role prompt, a language model, a pair of hands (the workbench) and an optional memory."""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Collection
from dataclasses import dataclass

from teamlab.core.actions import ALL_TOOLS, Reply, describe, parse_reply
from teamlab.core.errors import ProtocolError, StopRun
from teamlab.core.prompts import briefing, section
from teamlab.core.workbench import Workbench
from teamlab.harness import TraceLogger
from teamlab.llm.gateway import ChatModel, Message

ReplyCheck = Callable[[Reply], None]  # raises ProtocolError when the reply is not acceptable
MAX_FORMAT_RETRIES = 2


@dataclass(frozen=True)
class Step:
    """One reason-act cycle: the reply and what happened when its actions were executed."""

    reply: Reply
    observations: tuple[str, ...]


class Agent:
    """Decides (one model call, with bounded format retries) and acts (through the workbench)."""

    def __init__(
        self,
        agent_id: str,
        system_prompt: str,
        llm: ChatModel,
        workbench: Workbench,
        trace: TraceLogger,
        memory_steps: int = 0,
        tools: Collection[str] = ALL_TOOLS,
    ) -> None:
        self.agent_id = agent_id
        self._system_prompt = system_prompt
        self._llm = llm
        self._workbench = workbench
        self._trace = trace
        self._tools = tools
        self._memory: deque[str] = deque(maxlen=memory_steps)

    def step(self, brief: str, check: ReplyCheck | None = None) -> Step:
        """Decide and act once."""
        return self.act(self.decide(brief, check))

    def decide(self, brief: str, check: ReplyCheck | None = None) -> Reply:
        """Ask the model until the reply is well formed, at most ``1 + MAX_FORMAT_RETRIES`` times."""
        messages: list[Message] = [
            {"role": "system", "content": self._system_prompt},
            {"role": "user", "content": briefing(brief, self._recall())},
        ]
        error = ""
        for _ in range(1 + MAX_FORMAT_RETRIES):
            raw = self._llm.chat(messages, self.agent_id)
            self._trace.log("agent_reply", self.agent_id, {"text": raw})
            try:
                reply = parse_reply(raw)
                if check is not None:
                    check(reply)
                return reply
            except ProtocolError as exc:
                error = str(exc)
                self._trace.log("format_error", self.agent_id, {"error": error}, status="error")
                messages = [*messages[:2], *_correction(raw, error)]
        raise StopRun("unusable_replies", f"{self.agent_id}: {error}")

    def act(self, reply: Reply) -> Step:
        """Execute the reply's actions and remember the outcome."""
        observations = tuple(self._workbench.execute(self.agent_id, reply.actions, self._tools))
        self._memory.append(
            f"You said: {reply.text[:600] or '(nothing)'}\n"
            f"You did: {describe(reply.actions)}\n"
            "Result:\n" + "\n".join(observations)
        )
        return Step(reply, observations)

    def _recall(self) -> str | None:
        if not self._memory:
            return None
        return section("Your most recent steps (oldest first)", "\n\n---\n\n".join(self._memory))


def _correction(raw: str, error: str) -> list[Message]:
    """The two messages that show the model its rejected reply and the reason."""
    return [
        {"role": "assistant", "content": raw[:1500] or "(empty reply)"},
        {
            "role": "user",
            "content": f"Your reply was rejected and nothing was executed. {error} Reply again.",
        },
    ]
