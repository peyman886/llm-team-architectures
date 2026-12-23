"""Build ``report.html`` and ``report.pdf`` from ``docs/report/template.html`` and the result files.

    uv run python scripts/build_report.py

Every number in a table or chart is read from the metric files, never typed by hand. The PDF is printed by
a local Chrome or Edge, so the text, the fonts and the right-to-left layout are the same in both files.
"""

from __future__ import annotations

import base64
import json
import re
import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "docs" / "report" / "template.html"
FONT = ROOT / "web" / "public" / "fonts" / "Vazirmatn-Variable.woff2"
BROWSERS = (
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
)
COLOURS = {"A": "#257de0", "B": "#f47230", "C": "#00b894", "D": "#6a4ce2"}
COLOURS |= {"C-GUARD": "#00b894", "C-TRUST": "#8a94a0"}
NAMES = {"A": "تک‌عامل", "B": "گفت‌وگوی آزاد", "C": "خط تولید SOP", "D": "Contract Net"}
Run = dict[str, Any]


# --- reading ------------------------------------------------------------------------------------------


def runs(folder: str, file: str = "metrics_summary.json") -> dict[str, Run]:
    """The per-run metrics of one experiment; an experiment that has not run yet has no rows."""
    path = ROOT / folder / file
    if not path.is_file():
        return {}
    return dict(json.loads(path.read_text(encoding="utf-8"))["per_run"])


def mean(values: list[float]) -> float:
    return sum(values) / len(values)


# --- cells --------------------------------------------------------------------------------------------


def pass_rate(run: Run) -> float:
    """Rate over all tests of the scenario: after a change, the base and the change tests together."""
    return run.get("tpr_combined_official", run["tpr_official"])


def percent(value: float | None) -> str:
    return "–" if value is None else f"{100 * value:.1f}".removesuffix(".0") + "%"


def number(value: float) -> str:
    return f"{int(value + 0.5):,}"  # halves go up, as on the website


def flag(value: float) -> str:
    return '<b class="good">✓</b>' if value == 1 else '<b class="bad">✗</b>'


def architecture(run: Run) -> str:
    letter = run["architecture"]
    return f'<i class="dot" style="background:{COLOURS[letter]}"></i>{letter}'


def table(head: list[str], rows: list[list[str]], classes: str = "") -> str:
    """The first column is a name; all others hold numbers and are written left to right."""
    header = "".join(f"<th>{cell}</th>" for cell in head)
    body = "".join(
        "<tr>" + "".join(f'<td><bdi dir="ltr">{cell}</bdi></td>' for cell in row) + "</tr>" for row in rows
    )
    return f'<table class="{classes}"><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table>'


# --- tables -------------------------------------------------------------------------------------------


def summary_table(folder: str) -> str:
    """Means of the two trials per architecture and scenario, with the build and reliability checks."""
    strict = runs(folder, "metrics_hidden.json")
    groups: dict[tuple[int, str], list[Run]] = {}
    for run in runs(folder).values():
        groups.setdefault((run["scenario"], run["architecture"]), []).append(run)
    head = ["میانگین دو تکرار", "BuildValid", "APICompliance", "Reliable@2", "تست عمومی", "با تست پنهان"]
    head += ["CPR", "Regression", "فراخوانی", "توکن ورودی", "توکن خروجی", "کل توکن"]
    rows = []
    for (scenario, _), group in sorted(groups.items()):

        def average(field: str, group: list[Run] = group) -> float | None:
            values = [run[field] for run in group if isinstance(run.get(field), int | float)]
            return mean(values) if values else None

        hidden = [pass_rate(strict[run["run_id"]]) for run in group if run["run_id"] in strict]
        rows.append(
            [
                f"{architecture(group[0])} · s{scenario}",
                percent(average("build_valid")),
                percent(average("api_compliance")),
                flag(min(run["run_success"] for run in group)),
                percent(mean([pass_rate(run) for run in group])),
                percent(mean(hidden) if hidden else None),
                percent(average("cpr")),
                percent(average("regression_rate")),
                f"{average('llm_calls'):g}",
                number(average("prompt_tokens") or 0),
                number(average("completion_tokens") or 0),
                number(average("total_tokens") or 0),
            ]
        )
    return table(head, rows, "runs")


def base_table(folder: str) -> str:
    """Scenario 1: one row per run."""
    public, hidden = runs(folder), runs(folder, "metrics_hidden.json")
    head = ["اجرا", "تست عمومی", "با تست پنهان", "Success", "فراخوانی", "توکن ورودی", "توکن خروجی"]
    head += ["کل توکن", "پیام", "خطای یکپارچگی", "Handoff", "زمان (s)"]
    rows = []
    for name, run in sorted(public.items()):
        if run["scenario"] == 1:
            rows.append(
                [
                    f"{architecture(run)} · t{run['trial']}",
                    percent(run["tpr_official"]),
                    percent(hidden[name]["tpr_official"]) if name in hidden else "–",
                    flag(run["run_success"]),
                    number(run["llm_calls"]),
                    number(run["prompt_tokens"]),
                    number(run["completion_tokens"]),
                    number(run["total_tokens"]),
                    number(run["messages"]),
                    number(run["integration_errors"]),
                    handoff(run),
                    number(run["duration_seconds"]),
                ]
            )
    return table(head, rows, "runs")


def change_table(folder: str) -> str:
    """Scenario 2: the change, the regressions and the cost."""
    public, hidden = runs(folder), runs(folder, "metrics_hidden.json")
    head = ["اجرا", "تست پایه", "تست تغییر", "با تست پنهان", "CPR", "Regression", "Success", "فراخوانی"]
    head += ["کل توکن", "پیام", "خطای یکپارچگی", "Handoff", "زمان (s)"]
    rows = []
    for name, run in sorted(public.items()):
        if run["scenario"] == 2:
            both = hidden.get(name, {}).get("tpr_combined_official")
            rows.append(
                [
                    f"{architecture(run)} · t{run['trial']}",
                    percent(run["tpr_official"]),
                    percent(run["tpr_change_official"]),
                    percent(both),
                    percent(run["cpr"]),
                    percent(run["regression_rate"]),
                    flag(run["run_success"]),
                    number(run["llm_calls"]),
                    number(run["total_tokens"]),
                    number(run["messages"]),
                    number(run["integration_errors"]),
                    handoff(run),
                    number(run["duration_seconds"]),
                ]
            )
    return table(head, rows, "runs")


def handoff(run: Run) -> str:
    value = run["handoff_validity"]
    return percent(value) if isinstance(value, int | float) else "–"


# --- charts -------------------------------------------------------------------------------------------


def svg_text(x: float, y: float, text: str, anchor: str = "middle") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}">{text}</text>'


def quality_range(rates: list[float]) -> tuple[float, int]:
    """Lowest value of the quality axis and its number of steps."""
    if min(rates) >= 0.8:
        return 0.8, 4
    return 0.0, 5


def scatter(folder: str) -> str:
    """Quality against cost. Rings: public tests. Filled marks: public and hidden tests together."""
    public, hidden = runs(folder), runs(folder, "metrics_hidden.json")
    if not public:
        return ""
    width, height, left, right, top, bottom = 560, 236, 44, 14, 14, 38
    rates = [pass_rate(run) for run in [*public.values(), *hidden.values()]]
    y_min, steps = quality_range(rates)
    most = max(run["total_tokens"] for run in public.values())
    tick = next(size for size in (10_000, 20_000, 25_000, 50_000) if most / size <= 6)
    x_max = tick * (most // tick + 1)

    def x(tokens: float) -> float:
        return left + (width - left - right) * tokens / x_max

    def y(rate: float) -> float:
        return top + (height - top - bottom) * (1 - rate) / (1 - y_min)

    parts = []
    for i in range(steps + 1):
        rate = y_min + (1 - y_min) * i / steps
        parts.append(f'<path class="grid" d="M{left} {y(rate):.1f}H{width - right}"/>')
        parts.append(svg_text(left - 6, y(rate) + 3.5, f"{rate:.0%}", "end"))
    for tokens in range(0, x_max + 1, tick):
        parts.append(svg_text(x(tokens), height - 22, f"{tokens // 1000}K"))
    parts.append(svg_text((left + width) / 2, height - 5, "کل توکن اجرا"))
    for name, run in sorted(public.items()):
        strict = pass_rate(hidden.get(name, run))
        parts.append(mark(run, x(run["total_tokens"]), y(pass_rate(run)), y(strict)))
    return f'<svg viewBox="0 0 {width} {height}" direction="ltr" role="img">{"".join(parts)}</svg>'


def mark(run: Run, x: float, public_y: float, strict_y: float) -> str:
    """One run: a ring, a filled circle (scenario 1) or square (scenario 2), and a line between them."""
    colour = COLOURS[run["architecture"]]
    ring = f'<circle cx="{x:.1f}" cy="{public_y:.1f}" r="6" fill="#fff" stroke="{colour}" stroke-width="2"/>'
    line = f'<path d="M{x:.1f} {public_y:.1f}V{strict_y:.1f}" stroke="{colour}" stroke-dasharray="2 3"/>'
    if run["scenario"] == 1:
        core = f'<circle cx="{x:.1f}" cy="{strict_y:.1f}" r="4" fill="{colour}"/>'
    else:
        core = f'<rect x="{x - 3.5:.1f}" y="{strict_y - 3.5:.1f}" width="7" height="7" fill="{colour}"/>'
    return line + ring + core


def bars(rows: list[tuple[str, str, float, str]]) -> str:
    """Horizontal bars: (architecture, label, value, text at the end). The longest bar fills the space."""
    longest = max((value for _, _, value, _ in rows), default=1) or 1
    lines = [
        f'<div class="bar"><span>{label}</span>'
        f'<em><i style="width:{100 * value / longest:.1f}%;background:{COLOURS[letter]}"></i></em>'
        f'<bdi dir="ltr">{text}</bdi></div>'
        for letter, label, value, text in rows
    ]
    return f'<div class="bars">{"".join(lines)}</div>'


def token_bars(folder: str, scenario: int) -> str:
    groups: dict[str, list[float]] = {}
    for run in runs(folder).values():
        if run["scenario"] == scenario:
            groups.setdefault(run["architecture"], []).append(run["total_tokens"])
    rows = [(a, f"{a}: {NAMES[a]}", mean(v), number(mean(v))) for a, v in sorted(groups.items())]
    return bars(rows)


# --- building -----------------------------------------------------------------------------------------

BLOCKS: dict[str, Callable[..., str]] = {
    "summary_table": summary_table,
    "base_table": base_table,
    "change_table": change_table,
    "scatter": scatter,
    "token_bars": lambda folder, scenario: token_bars(folder, int(scenario)),
}


def build_html() -> str:
    """Replace every ``{{block argument ...}}`` of the template."""

    def fill(match: re.Match[str]) -> str:
        name, *arguments = match[1].split()
        if name == "font":
            return base64.b64encode(FONT.read_bytes()).decode("ascii")
        return BLOCKS[name](*arguments)

    return re.sub(r"\{\{(.+?)\}\}", fill, TEMPLATE.read_text(encoding="utf-8"))


def print_pdf(page: Path, target: Path) -> None:
    browser = next(path for path in BROWSERS if path.is_file())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        options = ["--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}"]
        command = [str(browser), *options, f"--print-to-pdf={target}", page.as_uri()]
        subprocess.run(command, check=True, capture_output=True, timeout=60)


def main() -> None:
    page = ROOT / "report.html"
    page.write_text(build_html(), encoding="utf-8", newline="\n")
    print_pdf(page, ROOT / "report.pdf")
    print("wrote report.html and report.pdf")


if __name__ == "__main__":
    main()
