"""Model profiles: everything that identifies a model and how to call it, read from ``configs/profiles``."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

import yaml

from teamlab.harness import PROJECT_ROOT, BudgetedLLMClient, TraceLogger

PROFILE_DIR = PROJECT_ROOT / "configs" / "profiles"


@dataclass(frozen=True)
class ModelProfile:
    """One model on one provider. All runs of an experiment share a single profile."""

    name: str
    model: str
    provider: str
    base_url: str
    temperature: float
    max_output_tokens: int
    max_input_tokens: int
    context_window: int
    supports_seed: bool = True
    reasoning_enabled: bool | None = None  # None: the field is not sent (some servers reject it)
    api_key_env: str | None = None  # name of the variable, never the key itself
    min_call_interval: float = 0.0
    timeout: int = 600

    @classmethod
    def load(cls, name: str) -> ModelProfile:
        data = yaml.safe_load((PROFILE_DIR / f"{name}.yaml").read_text(encoding="utf-8"))
        return cls(name=name, **data)

    def create_client(
        self, trace: TraceLogger, seed: int | None, max_calls: int | None, max_total_tokens: int | None
    ) -> BudgetedLLMClient:
        """Build the course client for this profile. The API key goes to the client and nowhere else."""
        return BudgetedLLMClient(
            trace,
            self.model,
            base_url=self.base_url,
            api_key=self._api_key(),
            temperature=self.temperature,
            seed=seed,
            max_calls=max_calls,
            max_total_tokens=max_total_tokens,
            max_input_tokens=self.max_input_tokens,
            max_output_tokens=self.max_output_tokens,
            timeout=self.timeout,
            min_call_interval=self.min_call_interval,
            reasoning_enabled=self.reasoning_enabled,
        )

    def _api_key(self) -> str:
        if self.api_key_env is None:
            return ""
        load_env_file(PROJECT_ROOT / ".env")
        key = os.environ.get(self.api_key_env, "")
        if not key:
            raise RuntimeError(f"Set {self.api_key_env} in .env to use the profile '{self.name}'.")
        return key


def load_env_file(path: Path) -> None:
    """Read KEY=VALUE lines into the environment; variables that are already set win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        name, separator, value = line.partition("=")
        if separator and not line.lstrip().startswith("#"):
            os.environ.setdefault(name.strip(), value.strip().strip("\"'"))
