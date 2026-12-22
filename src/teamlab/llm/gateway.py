"""Waits and retries around ``BudgetedLLMClient`` so that agents only see text in, text out."""

from __future__ import annotations

import time
from collections.abc import Callable, Sequence
from typing import Protocol

from teamlab.core.errors import StopRun
from teamlab.harness import BudgetedLLMClient, BudgetExceededError, LLMAPIError

Message = dict[str, str]


class ChatModel(Protocol):
    """What an agent needs from a language model."""

    def chat(self, messages: Sequence[Message], agent_id: str) -> str: ...


class LLMGateway:
    """Turns provider errors into short waits, and exhausted budgets into a clean stop.

    The course client already logs every ``llm_call`` and ``api_error``; nothing is logged twice here.
    """

    def __init__(
        self,
        client: BudgetedLLMClient,
        max_attempts: int = 8,
        base_delay: float = 5.0,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = client
        self._max_attempts = max_attempts
        self._base_delay = base_delay
        self._sleep = sleep

    def chat(self, messages: Sequence[Message], agent_id: str) -> str:
        for attempt in range(self._max_attempts):
            try:
                return str(self._client.chat(messages, agent_id=agent_id)["content"])
            except BudgetExceededError as exc:
                raise StopRun("budget_exhausted", str(exc)) from exc
            except LLMAPIError as exc:
                if not exc.retryable:
                    raise StopRun("api_error", str(exc)) from exc
                self._sleep(exc.retry_after or min(60.0, self._base_delay * 2**attempt))
        raise StopRun("api_unavailable", f"no answer after {self._max_attempts} attempts")
