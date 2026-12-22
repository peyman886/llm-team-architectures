"""Automated evaluator for MAS Assignment 4 (Mini Exchange).

Students run this against `tests_public/` to produce `metrics_summary.json`.
Teaching staff can pass `--hidden-tests tests_hidden` to compute official metrics.
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import statistics
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from toolkit import REQUIRED_DEFAULTS, REQUIRED_METHODS, pytest_startup_error, workspace_process_env


REQUIRED_FILES = [
    "mini_exchange/__init__.py",
    "mini_exchange/models.py",
    "mini_exchange/orderbook.py",
    "mini_exchange/exchange.py",
]

REQUIRED_TRACE_FIELDS = {
    "run_id",
    "scenario",
    "architecture",
    "trial",
    "timestamp",
    "agent_id",
    "event_type",
    "payload",
    "file_version",
    "status",
    "token_usage",
}

RUN_DIR_RE = re.compile(r"^s([12])_([A-Za-z0-9-]+)_t(\d+)$", re.IGNORECASE)


def _extract_dict_literal(py_file: Path, var_name: str) -> dict[str, Any]:
    if not py_file.exists():
        return {}
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id == var_name:
                    return ast.literal_eval(node.value)
        elif isinstance(node, ast.AnnAssign):
            if isinstance(node.target, ast.Name) and node.target.id == var_name and node.value:
                return ast.literal_eval(node.value)
    return {}


def _extract_test_names(py_file: Path) -> list[str]:
    if not py_file.exists():
        return []
    tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
    return [
        node.name
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    ]


def _check_build_and_api(run_dir: Path, timeout: int = 10) -> tuple[int, float]:
    for rel in REQUIRED_FILES:
        fpath = run_dir / rel
        if not fpath.exists():
            return 0, 0.0
        try:
            ast.parse(fpath.read_text(encoding="utf-8"), filename=str(fpath))
        except (OSError, UnicodeError, SyntaxError):
            return 0, 0.0

    probe = (
        "import inspect, json\n"
        "from mini_exchange import MiniExchange\n"
        "if not inspect.isclass(MiniExchange):\n"
        "    raise SystemExit(1)\n"
        f"req = {json.dumps(REQUIRED_METHODS)}\n"
        f"defaults = {json.dumps(REQUIRED_DEFAULTS)}\n"
        "ok = 0\n"
        "for name, exp_params in req.items():\n"
        "    fn = getattr(MiniExchange, name, None)\n"
        "    if not inspect.isfunction(fn) or inspect.iscoroutinefunction(fn):\n"
        "        continue\n"
        "    params = inspect.signature(fn).parameters\n"
        "    if list(params) != ['self', *exp_params]:\n"
        "        continue\n"
        "    expected = [defaults.get(p, inspect.Parameter.empty) for p in params]\n"
        "    if all(p.kind == p.POSITIONAL_OR_KEYWORD and type(p.default) is type(d)\n"
        "           and p.default == d for p, d in zip(params.values(), expected)):\n"
        "        ok += 1\n"
        "print('__PROBE__:' + json.dumps({'build': 1, 'api': ok / len(req)}))\n"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", probe],
            cwd=str(run_dir),
            env=workspace_process_env(run_dir),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        if proc.returncode != 0:
            return 0, 0.0
        for line in proc.stdout.splitlines():
            if line.startswith("__PROBE__:"):
                data = json.loads(line.split("__PROBE__:", 1)[1])
                return int(data["build"]), round(float(data["api"]), 4)
    except Exception:
        pass
    return 0, 0.0


def _run_pytest_isolated(
    run_dir: Path, test_files: list[Path], timeout: int = 20
) -> dict[str, bool]:
    existing = [p.resolve() for p in test_files if p.exists()]
    if not existing:
        return {}

    all_expected: dict[str, bool] = {}
    for tf in existing:
        for tname in _extract_test_names(tf):
            all_expected[f"{tf.name}::{tname}"] = False

    runner = (
        "import json, sys, pytest\n"
        "results = {}\n"
        "class Collector:\n"
        "    @pytest.hookimpl(hookwrapper=True)\n"
        "    def pytest_runtest_makereport(self, item, call):\n"
        "        outcome = yield\n"
        "        report = outcome.get_result()\n"
        "        name = getattr(item, 'originalname', None) or item.name\n"
        "        key = f'{item.path.name}::{name}'\n"
        "        if report.when == 'call':\n"
        "            results[key] = results.get(key, True) and report.passed\n"
        "        elif report.outcome != 'passed':\n"
        "            results[key] = False\n"
        "pytest.main(['-q', '--tb=no', '-p', 'no:cacheprovider', *sys.argv[1:]], plugins=[Collector()])\n"
        "print('__EVAL_JSON__:' + json.dumps(results))\n"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", runner, *[str(p) for p in existing]],
            cwd=str(run_dir),
            env=workspace_process_env(run_dir),
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        for line in proc.stdout.splitlines():
            if line.startswith("__EVAL_JSON__:"):
                parsed = json.loads(line.split("__EVAL_JSON__:", 1)[1])
                all_expected.update({key: bool(result) for key, result in parsed.items() if key in all_expected})
                return all_expected
    except Exception:
        pass
    return all_expected


def _weighted_tpr(results: dict[str, bool], weights_by_file: dict[str, dict[str, float]]) -> float:
    if not results:
        return 0.0
    num = 0.0
    den = 0.0
    for key, passed in results.items():
        fname, tname = key.split("::", 1) if "::" in key else ("", key)
        w = float(weights_by_file.get(fname, {}).get(tname, 1.0))
        den += w
        if passed:
            num += w
    return round(num / den, 4) if den > 0 else 0.0


def _analyze_trace(log_path: Path, scenario: int, arch: str) -> dict[str, Any]:
    if not log_path.exists():
        return {"trace_valid": False, "error": "TRACE_NOT_FOUND"}

    records: list[dict[str, Any]] = []
    valid_schema = True
    run_match = RUN_DIR_RE.fullmatch(log_path.stem)
    try:
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            if (not isinstance(rec, dict) or not REQUIRED_TRACE_FIELDS.issubset(rec)
                    or not isinstance(rec["payload"], dict) or not isinstance(rec["token_usage"], dict)
                    or rec["run_id"] != log_path.stem or rec["scenario"] != scenario
                    or rec["architecture"] != arch or not run_match
                    or rec["trial"] != int(run_match[3])):
                return {"trace_valid": False, "error": "INVALID_TRACE_RECORD"}
            records.append(rec)
    except Exception as exc:
        return {"trace_valid": False, "error": f"JSONL_PARSE_ERROR: {exc}"}

    llm_calls = 0
    prompt_tokens = 0
    completion_tokens = 0
    messages = 0
    file_overwrites = 0
    ownership_rejected = 0
    test_integration_errors = 0
    test_invocations = 0
    handoffs: list[dict[str, Any]] = []
    handoff_acks: list[dict[str, Any]] = []
    timestamps: list[datetime] = []

    for rec in records:
        et = rec.get("event_type")
        payload = rec.get("payload") or {}
        usage = rec.get("token_usage") or {}
        ts = rec.get("timestamp")
        if isinstance(ts, str):
            try:
                stamp = datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if stamp.tzinfo is None:
                    valid_schema = False
                else:
                    timestamps.append(stamp)
            except ValueError:
                valid_schema = False
        else:
            valid_schema = False

        if et == "llm_call":
            llm_calls += 1
            prompt = usage.get("prompt_tokens")
            completion = usage.get("completion_tokens")
            if type(prompt) is not int or type(completion) is not int:
                valid_schema = False
                continue
            valid_schema &= prompt >= 0 and completion >= 0
            valid_schema &= usage.get("total_tokens") == prompt + completion
            prompt_tokens += prompt
            completion_tokens += completion
        elif et == "message":
            messages += 1
        elif et == "file_overwrite":
            file_overwrites += 1
        elif et == "ownership_rejected":
            ownership_rejected += 1
        elif et == "tool_call" and payload.get("tool") == "run_public_tests":
            test_invocations += 1
            errs = set(payload.get("detected_error_types") or [])
            if errs & {"ImportError", "ModuleNotFoundError", "SyntaxError", "AttributeError", "TypeError"}:
                test_integration_errors += 1
        elif et == "handoff":
            handoffs.append(rec)
        elif et == "handoff_ack":
            handoff_acks.append(rec)

    total_tokens = prompt_tokens + completion_tokens
    budget_ok = "N/A"

    if arch.upper() == "C":
        if not handoffs:
            handoff_validity: float | str = 0.0
        else:
            ack_keys = {
                (
                    (a.get("payload") or {}).get("artifact_ref"),
                    (a.get("payload") or {}).get("receiver") or a.get("agent_id"),
                    a.get("file_version"),
                )
                for a in handoff_acks
            }
            valid_h = 0
            for h in handoffs:
                hp = h.get("payload") or {}
                aref = hp.get("artifact_ref")
                recv = hp.get("receiver")
                ver = h.get("file_version")
                if aref and recv and isinstance(ver, int) and (aref, recv, ver) in ack_keys:
                    valid_h += 1
            handoff_validity = round(valid_h / len(handoffs), 4)
    else:
        handoff_validity = "N/A"

    duration_s = (
        round((max(timestamps) - min(timestamps)).total_seconds(), 2)
        if len(timestamps) >= 2
        else 0.0
    )
    events = [record["event_type"] for record in records]
    checkpoints = [record["payload"].get("checkpoint_id") for record in records
                   if record["event_type"] == "checkpoint"]
    complete_trace = (events[:1] == ["run_start"] and events[-1:] == ["run_end"]
                      and events.count("run_start") == events.count("run_end") == 1
                      and "CP_final" in checkpoints)
    if scenario == 2:
        complete_trace &= "CP_pre_change" in checkpoints and "change_injected" in events
    return {
        "trace_valid": valid_schema and complete_trace,
        "budget_ok": budget_ok,
        "llm_calls": llm_calls,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "messages": messages,
        "file_overwrites": file_overwrites,
        "ownership_rejected": ownership_rejected,
        "public_test_invocations": test_invocations,
        "test_integration_errors": test_integration_errors,
        "integration_errors": file_overwrites + ownership_rejected + test_integration_errors,
        "handoff_validity": handoff_validity,
        "duration_seconds": duration_s,
    }


def evaluate_all(
    runs_dir: Path,
    logs_dir: Path,
    public_tests_dir: Path,
    hidden_tests_dir: Path | None = None,
) -> dict[str, Any]:
    pub_base = public_tests_dir / "test_base_public.py"
    pub_change = public_tests_dir / "test_change_public.py"
    hid_base = (hidden_tests_dir / "test_base_hidden.py") if hidden_tests_dir else None
    hid_change = (hidden_tests_dir / "test_change_hidden.py") if hidden_tests_dir else None

    base_files = [p for p in [pub_base, hid_base] if p and p.exists()]
    change_files = [p for p in [pub_change, hid_change] if p and p.exists()]

    weights_by_file: dict[str, dict[str, float]] = {}
    for tf in [*base_files, *change_files]:
        weights_by_file[tf.name] = _extract_dict_literal(tf, "TEST_WEIGHTS")
    cpr_mapping = _extract_dict_literal(pub_change, "CPR_MAPPING")

    per_run: dict[str, dict[str, Any]] = {}
    s1_base_results: dict[tuple[str, int], dict[str, bool]] = {}

    run_dirs = sorted(p for p in runs_dir.iterdir() if p.is_dir()) if runs_dir.exists() else []
    # Evaluate Scenario 1 before Scenario 2 so RegressionRate can compare against s1
    parsed_runs: list[tuple[int, str, int, Path]] = []
    for d in run_dirs:
        m = RUN_DIR_RE.match(d.name)
        if m:
            parsed_runs.append((int(m.group(1)), m.group(2).upper(), int(m.group(3)), d))
    parsed_runs.sort(key=lambda x: (x[0], x[1], x[2]))

    for scenario, arch, trial, rdir in parsed_runs:
        run_id = rdir.name
        build_valid, api_comp = _check_build_and_api(rdir)
        trace_info = _analyze_trace(logs_dir / f"{run_id}.jsonl", scenario, arch)

        base_res_pub = _run_pytest_isolated(rdir, [pub_base]) if build_valid else {}
        base_res_all = _run_pytest_isolated(rdir, base_files) if build_valid and base_files != [pub_base] else base_res_pub
        tpr_base_pub = _weighted_tpr(base_res_pub, weights_by_file)
        tpr_base_all = _weighted_tpr(base_res_all, weights_by_file)

        entry: dict[str, Any] = {
            "run_id": run_id,
            "scenario": scenario,
            "architecture": arch,
            "trial": trial,
            "build_valid": build_valid,
            "api_compliance": api_comp,
            "tpr_public": tpr_base_pub,
            "tpr_official": tpr_base_all,
            **trace_info,
        }

        if scenario == 1:
            s1_base_results[(arch, trial)] = base_res_all
            entry["run_success"] = int(
                build_valid == 1 and api_comp == 1.0 and tpr_base_all >= 0.75
            )
        else:
            chg_res_pub = _run_pytest_isolated(rdir, [pub_change]) if build_valid else {}
            chg_res_all = _run_pytest_isolated(rdir, change_files) if build_valid and change_files != [pub_change] else chg_res_pub
            tpr_chg_pub = _weighted_tpr(chg_res_pub, weights_by_file)
            tpr_chg_all = _weighted_tpr(chg_res_all, weights_by_file)

            # CPR over C1..C4
            passed_c = 0
            c_details: dict[str, int] = {}
            for cid in ("C1", "C2", "C3", "C4"):
                mapped = cpr_mapping.get(cid, [])
                ok = bool(mapped) and all(
                    chg_res_pub.get(f"{pub_change.name}::{t}", False) for t in mapped
                )
                if cid == "C4":
                    ok = ok and api_comp == 1.0
                c_details[cid] = int(ok)
                passed_c += int(ok)
            cpr = round(passed_c / 4.0, 4)

            # RegressionRate relative to paired Scenario 1 run (CP_pre_change)
            pre_map = s1_base_results.get((arch, trial), {})
            pre_passed = {k for k, v in pre_map.items() if v}
            post_passed = {k for k, v in base_res_all.items() if v}
            if not pre_passed:
                reg_rate: float | str = "N/A"
            else:
                reg_rate = round(len(pre_passed - post_passed) / len(pre_passed), 4)

            combined_all = {**base_res_all, **chg_res_all}
            entry.update(
                {
                    "tpr_change_public": tpr_chg_pub,
                    "tpr_change_official": tpr_chg_all,
                    "tpr_combined_official": _weighted_tpr(combined_all, weights_by_file),
                    "cpr": cpr,
                    "cpr_details": c_details,
                    "regression_rate": reg_rate,
                    "run_success": int(
                        build_valid == 1
                        and api_comp == 1.0
                        and _weighted_tpr(combined_all, weights_by_file) >= 0.75
                    ),
                }
            )
        per_run[run_id] = entry

    # Aggregate summary by (scenario, architecture)
    summary: dict[str, dict[str, Any]] = {}
    groups: dict[str, list[dict[str, Any]]] = {}
    for entry in per_run.values():
        key = f"s{entry['scenario']}_{entry['architecture']}"
        groups.setdefault(key, []).append(entry)

    for gkey, items in sorted(groups.items()):
        tprs = [x["tpr_official"] for x in items]
        tokens = [x.get("total_tokens", 0) for x in items]
        calls = [x.get("llm_calls", 0) for x in items]
        agg: dict[str, Any] = {
            "num_trials": len(items),
            "reliable_at_2": int(len(items) >= 2 and all(x["run_success"] == 1 for x in items)),
            "mean_tpr_official": round(statistics.mean(tprs), 4),
            "mean_total_tokens": round(statistics.mean(tokens), 1),
            "mean_llm_calls": round(statistics.mean(calls), 2),
        }
        if gkey.startswith("s2_"):
            agg["mean_cpr"] = round(statistics.mean(x["cpr"] for x in items), 4)
            num_regs = [x["regression_rate"] for x in items if isinstance(x["regression_rate"], (int, float))]
            agg["mean_regression_rate"] = round(statistics.mean(num_regs), 4) if num_regs else "N/A"
        summary[gkey] = agg

    return {
        "hidden_tests_used": bool(hidden_tests_dir and hidden_tests_dir.exists()),
        "summary": summary,
        "per_run": per_run,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate MAS HW4 Mini Exchange runs.")
    parser.add_argument("--runs-dir", type=Path, default=Path("runs"))
    parser.add_argument("--logs-dir", type=Path, default=Path("logs"))
    parser.add_argument("--public-tests", type=Path, default=Path("tests_public"))
    parser.add_argument("--hidden-tests", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=Path("metrics_summary.json"))
    args = parser.parse_args()
    if error := pytest_startup_error(Path.cwd()):
        parser.error(error)

    report = evaluate_all(
        runs_dir=args.runs_dir,
        logs_dir=args.logs_dir,
        public_tests_dir=args.public_tests,
        hidden_tests_dir=args.hidden_tests,
    )
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote evaluation summary to {args.output} ({len(report['per_run'])} runs evaluated).")


if __name__ == "__main__":
    main()
