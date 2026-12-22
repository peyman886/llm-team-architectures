"""Shared toolkit for MAS Assignment 4 (Mini Exchange).

Provides:
- TraceLogger: standardized JSONL trace writer.
- WorkspaceTools: sandboxed file I/O with permissive/guarded ownership modes,
  isolated pytest runner, and AST contract inspection.
- BudgetedLLMClient: OpenAI-compatible HTTP client (works with Ollama, Groq,
  OpenRouter and compatible model servers) with optional call/token caps.
- MockLLMClient: deterministic offline mock for the offline engineering gate.
"""

from __future__ import annotations

import ast
import json
import os
import re
import site
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, Sequence


REQUIRED_METHODS: dict[str, list[str]] = {
    "create_account": ["user_id", "cash", "asset"],
    "place_order": ["user_id", "side", "price", "quantity", "order_type"],
    "cancel_order": ["user_id", "order_id"],
    "get_account": ["user_id"],
    "get_order": ["order_id"],
    "get_orderbook": [],
    "get_trades": [],
}
REQUIRED_DEFAULTS = {"cash": 0, "asset": 0, "order_type": "LIMIT"}


def workspace_process_env(workspace: Path) -> dict[str, str]:
    """Pass runtime settings without inheriting API credentials into generated code."""
    runtime_vars = {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL"}
    env = {name: value for name, value in os.environ.items() if name.upper() in runtime_vars}
    env.update(PYTHONPATH=str(workspace.resolve()), PYTHONIOENCODING="utf-8",
               PYTHONDONTWRITEBYTECODE="1", PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    if site.ENABLE_USER_SITE:
        env["PYTHONUSERBASE"] = site.getuserbase()
    else:
        env["PYTHONNOUSERSITE"] = "1"
    return env


def pytest_startup_error(workspace: Path) -> str | None:
    """Check pytest in the same interpreter and environment used for grading."""
    try:
        proc = subprocess.run([sys.executable, "-m", "pytest", "--version"], cwd=workspace,
                              env=workspace_process_env(workspace), capture_output=True,
                              encoding="utf-8", errors="replace", timeout=15)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"Cannot start pytest: {exc}"
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        return f"Cannot start pytest: {detail[-1] if detail else f'exit status {proc.returncode}'}"
    return None


class BudgetExceededError(RuntimeError):
    """Raised when an LLM call would exceed the configured call or token cap."""


class LLMAPIError(RuntimeError):
    """Request did not return model content and did not consume the call budget."""

    def __init__(self, message: str, *, retryable: bool = True, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retryable = retryable
        self.retry_after = retry_after


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _estimate_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, (len(text) + 3) // 4)


def _estimate_messages_tokens(messages: Sequence[dict[str, Any]]) -> int:
    total = 0
    for msg in messages:
        total += 4 + _estimate_tokens(str(msg.get("role", "")))
        total += _estimate_tokens(str(msg.get("content", "")))
    return total


def _norm_relpath(path: str) -> str:
    return path.replace("\\", "/").lstrip("./")


class TraceLogger:
    """Appends standardized JSONL records to logs/<run_id>.jsonl."""

    def __init__(
        self,
        log_path: str | Path,
        run_id: str,
        scenario: int,
        architecture: str,
        trial: int,
    ) -> None:
        self.log_path = Path(log_path)
        self.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.run_id = run_id
        self.scenario = scenario
        self.architecture = architecture
        self.trial = trial

    def log(
        self,
        event_type: str,
        agent_id: str = "orchestrator",
        payload: dict[str, Any] | None = None,
        file_version: int | None = None,
        status: str = "ok",
        token_usage: dict[str, int] | None = None,
    ) -> dict[str, Any]:
        record = {
            "run_id": self.run_id,
            "scenario": self.scenario,
            "architecture": self.architecture,
            "trial": self.trial,
            "timestamp": _utc_now(),
            "agent_id": agent_id,
            "event_type": event_type,
            "payload": payload if payload is not None else {},
            "file_version": file_version,
            "status": status,
            "token_usage": token_usage
            if token_usage is not None
            else {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0},
        }
        with self.log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        return record

    def log_run_start(
        self,
        model_id: str,
        temperature: float,
        seed: int | None,
        mode: str,
        owner_map: dict[str, Any] | None = None,
        provider: str | None = None,
        reasoning_enabled: bool | None = None,
        native_actions: bool = False,
    ) -> dict[str, Any]:
        return self.log(
            "run_start",
            payload={
                "model_id": model_id,
                "temperature": temperature,
                "seed": seed,
                "mode": mode,
                "owner_map": owner_map or {},
                "provider": provider,
                "reasoning_enabled": reasoning_enabled,
                "native_actions": native_actions,
            },
        )

    def log_message(
        self, sender: str, receiver: str, content: str, extra: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        payload = {"sender": sender, "receiver": receiver, "content": content[:2000]}
        if extra:
            payload.update(extra)
        return self.log("message", agent_id=sender, payload=payload)

    def log_handoff(
        self, sender: str, receiver: str, artifact_ref: str, file_version: int, notes: str = ""
    ) -> dict[str, Any]:
        return self.log(
            "handoff",
            agent_id=sender,
            file_version=file_version,
            payload={
                "sender": sender,
                "receiver": receiver,
                "artifact_ref": _norm_relpath(artifact_ref),
                "notes": notes[:500],
            },
        )

    def log_handoff_ack(
        self, receiver: str, sender: str, artifact_ref: str, file_version: int
    ) -> dict[str, Any]:
        return self.log(
            "handoff_ack",
            agent_id=receiver,
            file_version=file_version,
            payload={
                "sender": sender,
                "receiver": receiver,
                "artifact_ref": _norm_relpath(artifact_ref),
            },
        )

    def log_checkpoint(self, name: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
        return self.log("checkpoint", payload={"checkpoint_id": name, **(details or {})})

    def log_change_injected(self, spec_name: str = "CHANGE_SPEC.md") -> dict[str, Any]:
        return self.log("change_injected", payload={"spec": spec_name})

    def log_run_end(self, status: str, reason: str = "") -> dict[str, Any]:
        return self.log("run_end", status=status, payload={"reason": reason})


class WorkspaceTools:
    """Sandboxed file tools, test runner, and AST contract inspector."""

    def __init__(
        self,
        workspace_dir: str | Path,
        trace: TraceLogger,
        tests_public_dir: str | Path = "tests_public",
        mode: str = "permissive",
        owner_map: dict[str, str | Iterable[str]] | None = None,
    ) -> None:
        if mode not in {"permissive", "guarded"}:
            raise ValueError(f"Unsupported mode: {mode}")
        self.workspace_dir = Path(workspace_dir).resolve()
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self.trace = trace
        self.tests_public_dir = Path(tests_public_dir).resolve()
        self.mode = mode
        self.owner_map: dict[str, set[str]] = {}
        for k, v in (owner_map or {}).items():
            norm_k = _norm_relpath(k)
            self.owner_map[norm_k] = {v} if isinstance(v, str) else set(v)
        self._versions: dict[str, int] = {}
        self._last_writer: dict[str, str] = {}
        # Pre-seed versions for any existing files (e.g., Scenario 2 workspace copy)
        for p in self.workspace_dir.rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts:
                rel = _norm_relpath(str(p.relative_to(self.workspace_dir)))
                self._versions[rel] = 1

    def _safe_path(self, rel_path: str) -> tuple[str, Path]:
        if not rel_path or not isinstance(rel_path, str):
            raise PermissionError("Invalid file path.")
        # Resolve before canonicalizing so ../ is never stripped into a local path.
        path = rel_path.replace("\\", "/")
        if path.startswith("/") or re.match(r"^[A-Za-z]:", path):
            raise PermissionError("File paths must be relative to the workspace.")
        candidate = (self.workspace_dir / path).resolve()
        try:
            relative = candidate.relative_to(self.workspace_dir)
        except ValueError as exc:
            raise PermissionError(f"Path escapes workspace: {rel_path}") from exc
        if candidate == self.workspace_dir:
            raise PermissionError("Path must point to a file inside workspace.")
        return relative.as_posix(), candidate

    def files_list(self, agent_id: str = "orchestrator") -> list[str]:
        files = sorted(
            _norm_relpath(str(p.relative_to(self.workspace_dir)))
            for p in self.workspace_dir.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc")
        )
        self.trace.log(
            "tool_call", agent_id=agent_id, payload={"tool": "files_list", "count": len(files)}
        )
        return files

    def file_read(self, path: str, agent_id: str = "orchestrator") -> dict[str, Any]:
        norm, target = self._safe_path(path)
        if not target.exists():
            self.trace.log(
                "tool_call",
                agent_id=agent_id,
                status="error",
                payload={"tool": "file_read", "path": norm, "error": "FILE_NOT_FOUND"},
            )
            return {"ok": False, "path": norm, "version": 0, "error": "FILE_NOT_FOUND"}
        content = target.read_text(encoding="utf-8")
        version = self._versions.get(norm, 1)
        self.trace.log(
            "tool_call",
            agent_id=agent_id,
            file_version=version,
            payload={"tool": "file_read", "path": norm, "chars": len(content)},
        )
        return {"ok": True, "path": norm, "version": version, "content": content}

    def file_write(self, agent_id: str, path: str, content: str) -> dict[str, Any]:
        norm, target = self._safe_path(path)
        if self.mode == "guarded":
            allowed = self.owner_map.get(norm, set())
            if agent_id not in allowed:
                cur_v = self._versions.get(norm, 0)
                self.trace.log(
                    "ownership_rejected",
                    agent_id=agent_id,
                    file_version=cur_v,
                    status="rejected",
                    payload={
                        "tool": "file_write",
                        "path": norm,
                        "error": "NOT_OWNER",
                        "allowed_owners": sorted(allowed),
                    },
                )
                return {
                    "ok": False,
                    "path": norm,
                    "version": cur_v,
                    "error": "NOT_OWNER",
                }

        prev_writer = self._last_writer.get(norm)
        existed = target.exists()
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        new_version = self._versions.get(norm, 0) + 1
        self._versions[norm] = new_version
        self._last_writer[norm] = agent_id

        if self.mode == "permissive" and existed and prev_writer and prev_writer != agent_id:
            self.trace.log(
                "file_overwrite",
                agent_id=agent_id,
                file_version=new_version,
                payload={"path": norm, "previous_writer": prev_writer},
            )

        self.trace.log(
            "tool_call",
            agent_id=agent_id,
            file_version=new_version,
            payload={"tool": "file_write", "path": norm, "chars": len(content)},
        )
        return {"ok": True, "path": norm, "version": new_version}

    def run_public_tests(
        self,
        phase: str = "base",
        agent_id: str = "orchestrator",
        timeout: int = 15,
    ) -> dict[str, Any]:
        base_file = self.tests_public_dir / "test_base_public.py"
        change_file = self.tests_public_dir / "test_change_public.py"
        if phase == "base":
            targets = [str(base_file)]
        elif phase == "change":
            targets = [str(base_file), str(change_file)]
        elif phase == "change_only":
            targets = [str(change_file)]
        else:
            raise ValueError(f"Unknown test phase: {phase}")

        cmd = [sys.executable, "-m", "pytest", "-q", "--tb=short", "-p", "no:cacheprovider", *targets]
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.workspace_dir),
                env=workspace_process_env(self.workspace_dir),
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            combined = (proc.stdout + "\n" + proc.stderr).strip()
            if not combined and proc.returncode != 0:
                exit_status = hex(proc.returncode) if os.name == "nt" else str(proc.returncode)
                combined = f"pytest exited with status {exit_status} before reporting results."
            passed = _extract_count(combined, r"(\d+)\s+passed")
            failed = _extract_count(combined, r"(\d+)\s+failed")
            errors = _extract_count(combined, r"(\d+)\s+error")
            error_types = sorted(
                set(re.findall(r"\b(ImportError|ModuleNotFoundError|SyntaxError|AttributeError|TypeError)\b", combined))
            )
            res = {
                "ok": proc.returncode == 0,
                "returncode": proc.returncode,
                "phase": phase,
                "passed": passed,
                "failed": failed,
                "errors": errors,
                "detected_error_types": error_types,
                "output": combined[-3000:],
            }
        except subprocess.TimeoutExpired:
            res = {
                "ok": False,
                "returncode": -1,
                "phase": phase,
                "passed": 0,
                "failed": 0,
                "errors": 1,
                "detected_error_types": ["TimeoutExpired"],
                "output": f"pytest timed out after {timeout}s",
            }

        self.trace.log(
            "tool_call",
            agent_id=agent_id,
            status="ok" if res["ok"] else "failed",
            payload={
                "tool": "run_public_tests",
                "phase": phase,
                "passed": res["passed"],
                "failed": res["failed"],
                "errors": res["errors"],
                "detected_error_types": res["detected_error_types"],
            },
        )
        return res

    def contract_inspect(
        self,
        path: str = "mini_exchange/exchange.py",
        agent_id: str = "orchestrator",
    ) -> dict[str, Any]:
        norm, target = self._safe_path(path)
        if not target.exists():
            res = {"ok": False, "path": norm, "error": "FILE_NOT_FOUND", "missing": list(REQUIRED_METHODS)}
        else:
            try:
                tree = ast.parse(target.read_text(encoding="utf-8"), filename=norm)
            except SyntaxError as exc:
                res = {"ok": False, "path": norm, "error": f"SyntaxError: {exc}", "missing": list(REQUIRED_METHODS)}
            else:
                cls_node = next(
                    (n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "MiniExchange"),
                    None,
                )
                if cls_node is None:
                    res = {"ok": False, "path": norm, "error": "CLASS_NOT_FOUND", "missing": list(REQUIRED_METHODS)}
                else:
                    found_methods = {item.name: item for item in cls_node.body
                                     if isinstance(item, ast.FunctionDef)}
                    missing = [m for m in REQUIRED_METHODS if m not in found_methods]
                    bad_sigs = {
                        m: {"expected": exp, "found": ast.unparse(found_methods[m].args)}
                        for m, exp in REQUIRED_METHODS.items()
                        if m in found_methods and not _matches_ast_signature(found_methods[m], exp)
                    }
                    res = {
                        "ok": not missing and not bad_sigs,
                        "path": norm,
                        "missing": missing,
                        "signature_mismatches": bad_sigs,
                    }

        self.trace.log(
            "tool_call",
            agent_id=agent_id,
            status="ok" if res["ok"] else "failed",
            payload={"tool": "contract_inspect", **res},
        )
        return res


def _extract_count(text: str, pattern: str) -> int:
    m = re.search(pattern, text)
    return int(m.group(1)) if m else 0


def _matches_ast_signature(method: ast.FunctionDef, expected: list[str]) -> bool:
    args = method.args
    if args.posonlyargs or args.kwonlyargs or args.vararg or args.kwarg:
        return False
    if [arg.arg for arg in args.args] != ["self", *expected]:
        return False
    defaults = [REQUIRED_DEFAULTS[name] for name in expected if name in REQUIRED_DEFAULTS]
    return len(args.defaults) == len(defaults) and all(
        isinstance(node, ast.Constant) and type(node.value) is type(value) and node.value == value
        for node, value in zip(args.defaults, defaults)
    )


class BudgetedLLMClient:
    """OpenAI-compatible LLM client enforcing call and token budgets."""

    def __init__(
        self,
        trace: TraceLogger,
        model: str,
        base_url: str = "http://localhost:11434/v1",
        api_key: str = "",
        temperature: float = 0.2,
        seed: int | None = None,
        max_calls: int | None = None,
        max_total_tokens: int | None = None,
        max_input_tokens: int | None = None,
        max_output_tokens: int = 2048,
        timeout: int = 120,
        max_consecutive_api_errors: int = 5,
        min_call_interval: float = 0,
        reasoning_enabled: bool | None = None,
        action_functions: Sequence[dict[str, Any]] = (),
    ) -> None:
        self.trace = trace
        self.model = model
        self.base_url = base_url.rstrip("/")
        self._api_key = api_key
        self.temperature = temperature
        self.seed = seed
        self.max_calls = max_calls
        self.max_total_tokens = max_total_tokens
        self.max_input_tokens = max_input_tokens
        self.max_output_tokens = max_output_tokens
        self.timeout = timeout
        self.max_consecutive_api_errors = max_consecutive_api_errors
        self.min_call_interval = min_call_interval
        self.reasoning_enabled = reasoning_enabled
        self.action_functions = tuple(action_functions)
        self._next_request_at = 0.0

        self.calls_used = 0
        self.prompt_tokens_used = 0
        self.completion_tokens_used = 0
        self._consecutive_api_errors = 0

    @property
    def total_tokens_used(self) -> int:
        return self.prompt_tokens_used + self.completion_tokens_used

    def _estimate_input(self, messages: Sequence[dict[str, Any]]) -> int:
        tool_tokens = _estimate_tokens(json.dumps(self.action_functions)) if self.action_functions else 0
        return _estimate_messages_tokens(messages) + tool_tokens

    def _check_budget_before_call(self, messages: Sequence[dict[str, Any]]) -> int:
        est_prompt = self._estimate_input(messages)
        if self.max_calls is not None and self.calls_used >= self.max_calls:
            raise BudgetExceededError(f"Call budget exhausted ({self.calls_used}/{self.max_calls}).")
        if self.max_input_tokens is not None and est_prompt > self.max_input_tokens:
            raise BudgetExceededError(
                f"Estimated input tokens ({est_prompt}) exceed per-call cap ({self.max_input_tokens})."
            )
        reserved = self.total_tokens_used + est_prompt + self.max_output_tokens
        if self.max_total_tokens is not None and reserved > self.max_total_tokens:
            raise BudgetExceededError(
                f"Remaining tokens cannot cover the estimated input and full output allowance "
                f"({reserved}/{self.max_total_tokens})."
            )
        return est_prompt

    def _raw_request(self, messages: Sequence[dict[str, Any]]) -> tuple[str, dict[str, int]]:
        url = f"{self.base_url}/chat/completions"
        body: dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "temperature": self.temperature,
            "max_tokens": self.max_output_tokens,
        }
        if self.seed is not None:
            body["seed"] = self.seed
        if self.reasoning_enabled is not None:
            body["reasoning"] = {"enabled": self.reasoning_enabled}
        if self.action_functions:
            body["tools"] = [{"type": "function", "function": function} for function in self.action_functions]
            body["tool_choice"] = "required"
            body["parallel_tool_calls"] = False

        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        req = urllib.request.Request(
            url, data=json.dumps(body).encode("utf-8"), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                raw_response = resp.read()
        except urllib.error.HTTPError as exc:
            retryable = exc.code in {408, 429} or 500 <= exc.code < 600
            header = exc.headers.get("Retry-After", "")
            delay = int(header) if re.fullmatch(r"[0-9]{1,10}", header) else None
            message = f"HTTP {exc.code}: {exc.reason}"
            if delay is not None:
                message += f" (retry after {delay}s)"
            raise LLMAPIError(message, retryable=retryable and (delay is None or delay <= 60),
                              retry_after=delay) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise LLMAPIError(str(exc)) from exc

        # A transport success consumes a call even if the body contains no usable
        # model action. Retain any reported usage when recovering from that response.
        try:
            data = json.loads(raw_response)
        except (ValueError, UnicodeError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        try:
            message = data["choices"][0]["message"]
            content = message.get("content", "")
            if self.action_functions and message.get("tool_calls"):
                function = message["tool_calls"][0]["function"]
                arguments = json.loads(function["arguments"])
                if isinstance(arguments, dict):
                    content = json.dumps({**arguments, "action": function["name"]}, ensure_ascii=False)
        except (AttributeError, KeyError, IndexError, TypeError, json.JSONDecodeError):
            content = ""
        if not isinstance(content, str):
            content = ""

        usage_raw = data.get("usage")
        if not isinstance(usage_raw, dict):
            usage_raw = {}
        prompt_t = usage_raw.get("prompt_tokens")
        comp_t = usage_raw.get("completion_tokens")
        if type(prompt_t) is not int or prompt_t <= 0:
            prompt_t = self._estimate_input(messages)
        if type(comp_t) is not int or comp_t < 0:
            comp_t = _estimate_tokens(content)
        return content, {
            "prompt_tokens": prompt_t,
            "completion_tokens": comp_t,
            "total_tokens": prompt_t + comp_t,
        }

    def chat(
        self,
        messages: Sequence[dict[str, Any]],
        agent_id: str = "agent",
    ) -> dict[str, Any]:
        """Send a chat completion request, enforcing budgets and logging to Trace."""
        self._check_budget_before_call(messages)
        delay = self._next_request_at - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self._next_request_at = time.monotonic() + self.min_call_interval
        try:
            content, usage = self._raw_request(messages)
        except LLMAPIError as exc:
            self._consecutive_api_errors += 1
            self.trace.log(
                "api_error",
                agent_id=agent_id,
                status="error",
                payload={
                    "error": str(exc)[:500],
                    "consecutive_errors": self._consecutive_api_errors,
                },
            )
            raise

        self._consecutive_api_errors = 0
        self.calls_used += 1
        self.prompt_tokens_used += usage["prompt_tokens"]
        self.completion_tokens_used += usage["completion_tokens"]

        self.trace.log(
            "llm_call",
            agent_id=agent_id,
            status="ok",
            token_usage=usage,
            payload={
                "call_index": self.calls_used,
                "model": self.model,
                "response_preview": content[:400],
            },
        )
        if (
            (self.max_total_tokens is not None and self.total_tokens_used > self.max_total_tokens)
            or (self.max_input_tokens is not None and usage["prompt_tokens"] > self.max_input_tokens)
            or usage["completion_tokens"] > self.max_output_tokens
        ):
            raise BudgetExceededError("Measured usage exceeded a token cap; the response was not applied.")
        return {"content": content, "usage": usage, "call_index": self.calls_used}


class MockLLMClient(BudgetedLLMClient):
    """Offline mock client for the engineering gate (zero API calls)."""

    def __init__(
        self,
        trace: TraceLogger,
        responses: Sequence[str | Callable[[Sequence[dict[str, Any]]], str] | Exception],
        **kwargs: Any,
    ) -> None:
        super().__init__(trace=trace, model=kwargs.pop("model", "mock-llm"), **kwargs)
        self._responses = list(responses)
        self._cursor = 0

    def _raw_request(self, messages: Sequence[dict[str, Any]]) -> tuple[str, dict[str, int]]:
        if self._cursor >= len(self._responses):
            item: Any = self._responses[-1] if self._responses else ""
        else:
            item = self._responses[self._cursor]
            self._cursor += 1
        if isinstance(item, Exception):
            raise item
        content = item(messages) if callable(item) else str(item)
        prompt_t = self._estimate_input(messages)
        comp_t = _estimate_tokens(content)
        return content, {
            "prompt_tokens": prompt_t,
            "completion_tokens": comp_t,
            "total_tokens": prompt_t + comp_t,
        }
